"""Matched learned-bridge and uncoupled continuation; save final research states."""
from pathlib import Path
import ast,hashlib,json,random,re,sys,time
import torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from dual_core import restore_dual
from synchronized_dual import SynchronizedDualTSI,restore_synchronized
from source_spans import SOURCE_PATTERN
broaden='--broaden' in sys.argv
OUT=W/('dual-sync-training-v2' if broaden else 'dual-sync-training-v1');OUT.mkdir(exist_ok=True)
if (OUT/'protocol.json').exists():raise RuntimeError('Preserve existing work')
torch.set_num_threads(2);torch.manual_seed(2026102131);rng=random.Random(2026102131)
path=W/('dual-sync-training-v1/control-last.pt' if broaden else 'dual-error-practice-v3/last.pt');cp=torch.load(path,weights_only=True)
models={'control':restore_dual(cp),'coupled':restore_synchronized(torch.load(W/'dual-sync-training-v1/coupled-last.pt',weights_only=True)) if broaden else SynchronizedDualTSI(cp)}
model=models['coupled'];core=model.cores[1];tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
tree=ast.parse((W/'train_error_corrector.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('fingerprint','pack','loss','assess','generate')],type_ignores=[]),'helpers','exec'))
data=json.loads((W/('dual-correction-curriculum-v1/dataset.json' if broaden else 'dual-error-correction-v1/dataset.json')).read_text(encoding='utf-8'))
train,dev,test,retention=[data[k] for k in ['train','dev','previous_test' if broaden else 'test','retention']]
# New combinatorial holdout, no answers used by training or checkpoint selection.
fresh=[]
names=['Halina','Juliusz','Kinga','Leon'] if broaden else ['Teresa','Konrad','Sabina','Robert'];objects=['lupę','kompas','linę','dzwonek'] if broaden else ['telefon','ołówek','aparat','portfel']
for i in range(8):
    a,b=names[i%4],names[(i+1)%4];obj,other=objects[i%4],objects[(i+1)%4];sid=1+i%2;otherid=3-sid
    facts=[f'[S{sid}] {a} ma {obj}.',f'[S{otherid}] {b} ma {other}.']
    if i>=4:facts.reverse()
    prompt='Źródła:\n'+'\n'.join(facts)+f'\nPytanie: Co ma {a}?'
    draft=models['control'].answer(prompt,max_new_tokens=60,core_number=1)['text']
    quoted='\n'.join('> '+line for line in draft.strip().splitlines())
    fresh.append({'kind':'dialogue_grounded','original_prompt':prompt,'draft':draft,'prompt':prompt+'\n\nSzkic odpowiedzi pierwszego rdzenia (nie źródło):\n'+quoted+'\n\nSprawdź szkic na podstawie źródeł. Popraw ewentualne błędy i podaj pełną odpowiedź z właściwym oznaczeniem źródła.','answer':f'{a} ma {obj}. [S{sid}]','expected_source':f'S{sid}'})
assert not {r['original_prompt'] for r in fresh}&{r.get('original_prompt',r['prompt']) for rows in data.values() if isinstance(rows,list) for r in rows}
first_hash={n:fingerprint(m.cores[0]) for n,m in models.items()};router_hash={n:fingerprint(m.router) for n,m in models.items()}
optimizers={}
for name,m in models.items():
    for p in m.parameters():p.requires_grad_(False)
    for n,p in m.cores[1].named_parameters():
        if not n.startswith('retained.') or n.startswith('retained.language.expansion_context.'):p.requires_grad_(True)
    groups=[{'params':[p for p in m.cores[1].parameters() if p.requires_grad],'lr':.00002}]
    if name=='coupled':m.sync_logit.requires_grad_(True);groups.append({'params':[m.sync_logit],'lr':.001})
    optimizers[name]=torch.optim.AdamW(groups,weight_decay=.01)
    if broaden:
        state=torch.load(W/'dual-sync-training-v1'/(name+'-optimizer.pt'),weights_only=True)
        optimizers[name].load_state_dict(state['optimizer'])
baseline={}
for name,m in models.items():
    model=m;core=m.cores[1];baseline[name]={'dev_loss':assess(dev),'retention_loss':assess(retention)}
protocol={'start_checkpoint_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'steps':40,'same_batches_and_dropout_seeds':True,'first_core_and_router_frozen':True,'trainable_second_core_and_bridge':True,'initial_strength':float(models['coupled'].sync_logit.sigmoid().detach()),'checkpoint_policy':'Keep last state even if dev worsens; stop on nonfinite values or drastic retention degradation.','optimizer_restart':'Both arms start fresh matched optimizers from the saved trained weights.','test_used_for_gradients_or_selection':False,'baseline':baseline,'fresh_holdout_n':len(fresh),'deployed':False}
if broaden:
    protocol.update(training_n=len(train),optimizer_restart='Continue both saved AdamW states; new deterministic data schedule, not an exact uninterrupted RNG resume.',prior_coupled_checkpoint_sha256=hashlib.sha256((W/'dual-sync-training-v1/coupled-last.pt').read_bytes()).hexdigest(),previous_phase_steps=40)
(OUT/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8')
(OUT/'fresh-test.json').write_text(json.dumps(fresh,ensure_ascii=False,indent=2),encoding='utf-8')
history=[];schedule=[];started=time.monotonic();gate_gradient=None
for step in range(1,41):
    indices=rng.sample(range(len(train)),3);ri=rng.randrange(len(retention));schedule.append({'errors':indices,'retention':ri});rows=[train[i] for i in indices]+[retention[ri]]
    losses={}
    for name,m in models.items():
        model=m;core=m.cores[1];m.cores[0].eval();core.train();torch.manual_seed(2026102140+step)
        value=loss(rows)
        if not torch.isfinite(value):raise RuntimeError('Nonfinite training loss')
        opt=optimizers[name];opt.zero_grad(set_to_none=True);value.backward()
        if name=='coupled' and step==1:
            gate_gradient=float(m.sync_logit.grad);assert abs(gate_gradient)>0
        torch.nn.utils.clip_grad_norm_([p for p in m.parameters() if p.requires_grad],1);opt.step();losses[name]=float(value.detach())
    if step%10==0:
        entry={'step':step,'seconds':round(time.monotonic()-started,1),'arms':{}}
        for name,m in models.items():
            model=m;core=m.cores[1];dl=assess(dev);rl=assess(retention)
            assert fingerprint(m.cores[0])==first_hash[name] and fingerprint(m.router)==router_hash[name]
            entry['arms'][name]={'dev_loss':dl,'retention_loss':rl,'last_batch_loss':losses[name]}
            payload=m.checkpoint(cp,step);payload['deployed']=False;torch.save(payload,OUT/(name+'-last.pt'))
            torch.save({'step':step,'optimizer':optimizers[name].state_dict(),'torch_rng':torch.get_rng_state(),'python_rng':rng.getstate()},OUT/(name+'-optimizer.pt'))
        entry['strength']=float(models['coupled'].sync_logit.sigmoid().detach());history.append(entry)
        (OUT/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8');(OUT/'schedule.json').write_text(json.dumps(schedule,indent=2),encoding='utf-8');print(json.dumps(entry),flush=True)
        if any(entry['arms'][n]['retention_loss']>baseline[n]['retention_loss']*1.5 for n in models):break
results={}
for name,m in models.items():
    model=m;core=m.cores[1];m.eval();outputs={}
    for group,rows in [('previous_test',test),('fresh_test',fresh),('retention',retention)]:
        outputs[group]=generate(rows)
        (OUT/(name+'-'+group+'.json')).write_text(json.dumps(outputs[group],ensure_ascii=False,indent=2),encoding='utf-8')
    results[name]={'summary':{k:{'correct':sum(r['exact'] for r in v),'n':len(v)} for k,v in outputs.items()},'first_core_unchanged':fingerprint(m.cores[0])==first_hash[name],'router_unchanged':fingerprint(m.router)==router_hash[name]}
saved=torch.load(OUT/'coupled-last.pt',weights_only=True);restored=restore_synchronized(saved)
model=models['coupled'];core=model.cores[1];x,y,p,g,label=pack([dev[0]])
with torch.inference_mode():
    expected=core(x,p,g);actual=restored.cores[1](x,p,g)
    roundtrip=all(torch.equal(a,b) for a,b in zip(expected,actual));assert roundtrip
report={'steps':step,'initial_bridge_gradient':gate_gradient,'final_strength':float(models['coupled'].sync_logit.sigmoid().detach()),'roundtrip_exact':roundtrip,'results':results,'history':history,'protocol':protocol,'deployed':False}
(OUT/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps({'results':results,'strength':report['final_strength'],'roundtrip_exact':roundtrip}),flush=True)
