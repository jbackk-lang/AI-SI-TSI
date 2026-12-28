"""Decoder rehearsal with fading single-branch hints and unseen evaluation."""
from pathlib import Path
import ast,json,random,sys,time,copy,hashlib
import torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
from full_text_source import FullTextSource
from source_spans import SOURCE_PATTERN
torch.set_num_threads(2);torch.manual_seed(2026102195);rng=random.Random(2026102195)
OUT=W/'joint-rehearsal-v1';OUT.mkdir(exist_ok=True)
if (OUT/'protocol.json').exists():raise RuntimeError('Preserve preceding run')
cp=torch.load(W/'joint-core-training-v1/joint.pt',weights_only=True);model=restore_joint(cp);core=model.cores[1];tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
for file,names in [('train_error_corrector.py',('pack',)),('train_source_feedback.py',('cache','batch_cached')),('probe_half_hint.py',('attach',))]:
    tree=ast.parse((W/file).read_text(encoding='utf-8'))
    exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names],type_ignores=[]),'helpers','exec'))
hint='\nWskazówka: Sprawdź, czy odpowiedź zaczyna się od pełnego imienia ze źródła. Nie pomijaj początku imienia ani zdania.'
d=json.loads((W/'definition-training-v1/dataset.json').read_text(encoding='utf-8'))
f=json.loads((W/'dual-correction-curriculum-v1/dataset.json').read_text(encoding='utf-8'))
old=json.loads((W/'dual-core-v1/dataset.json').read_text(encoding='utf-8'))
def build(names,objects,n):
    rows=[]
    for i in range(n):
        a,b=names[i%len(names)],names[(i+1)%len(names)];obj,other=objects[(i//len(names))%len(objects)],objects[(i//len(names)+1)%len(objects)]
        sid=1+(i//2)%2;oid=3-sid
        sources=[f'[S{sid}] {a} ma {obj}.',f'[S{oid}] {b} ma {other}.']
        if i%2:sources.reverse()
        question=('Co ma {a}?' if i<len(names)*len(objects) else 'Jaką rzecz ma {a}?').format(a=a)
        prompt='Źródła:\n'+'\n'.join(sources)+'\nPytanie: '+question
        if (i//4)%2:
            prompt+='\n\nBłędna odpowiedź pierwszego rdzenia (szkic, nie źródło):\n> '+f'{b} ma {other}. [S{sid}]'+'\n\nSprawdź szkic na podstawie źródeł. Popraw błędy i podaj pełną odpowiedź z właściwym oznaczeniem źródła.'
        rows.append({'kind':'dialogue_grounded','prompt':prompt,'answer':f'{a} ma {obj}. [S{sid}]','expected_source':f'S{sid}'})
    assert len({r['prompt'] for r in rows})==len(rows),'Repeated generated tasks'
    return rows
fresh_train=build(['Agata','Roman','Natalia','Robert','Eliza','Marek','Alicja','Wiktor'],['torbę','notes','szalik','długopis','koszyk','klucz'],96)
fresh_dev=build(['Marcel','Liliana','Zenon','Olga'],['walizkę','mapę','lampę','kredkę'],24)
fresh_test=build(['Bożena','Kazimierz','Dariusz','Patrycja'],['piórnik','latarkę','zeszyt','bilet'],24)
facts=[r for r in f['train'] if r.get('kind')=='dialogue_grounded']+fresh_train
train_prompts={r['prompt'] for r in facts+d['train']}
assert not train_prompts&{r['prompt'] for r in fresh_dev+fresh_test+f['previous_test']+old['test']}
(OUT/'dataset.json').write_text(json.dumps({'facts_train':facts,'definitions_train':d['train'],'dev':fresh_dev,'test':fresh_test},ensure_ascii=False,indent=2),encoding='utf-8')
for p in model.parameters():p.requires_grad_(False)
allowed=('cores.1.query.','cores.1.key.','cores.1.gate.','source_position.')
immutable={k:v.clone() for k,v in model.state_dict().items() if not k.startswith(allowed)}
def normal_constants(rows):return [tuple(v.clone() if isinstance(v,torch.Tensor) else v for v in row) for row in rows]
cached={}
for name,rows in [('facts',facts),('definitions',d['train']),('dev',fresh_dev),('definition_dev',d['dev'])]:
    cached[name]=normal_constants(cache(rows));print(json.dumps({'cached':name,'n':len(rows)}),flush=True)
# Single-branch hint cache is produced one example at a time. No hint at inference.
normal_represent=model.cores[1].represent;attach(model,1)
hinted=[]
for r in facts:hinted.extend(normal_constants(cache([r])))
model.cores[1].represent=normal_represent
cached['hinted']=hinted
def objective(rows,auxiliary=True):
    x,y,g,h,base,label=batch_cached(rows);p=(y!=-100).long().argmax(-1)+1
    sel=model.definition_selection(base,x,p,g)
    lp,_,aux=model.source_decode(h,sel,x,g,prefixes=p,return_aux=True)
    nll=F.nll_loss(lp.flatten(0,1),y.flatten(),ignore_index=-100)
    if not auxiliary:return nll
    valid=y!=-100;matches=(aux['values'][:,None,:]==y[:,:,None])&((g==label[:,None])&(g>0))[:,None,:]
    copyable=matches.any(-1)&valid
    ptr=-(aux['attention']*matches).sum(-1).clamp_min(1e-9).log()[copyable].mean() if copyable.any() else nll*0
    gate=F.binary_cross_entropy(aux['copy_weight'].squeeze(-1).clamp(1e-6,1-1e-6)[valid],copyable.float()[valid])
    return nll+.2*ptr+.1*gate
@torch.inference_mode()
def assess(rows):return sum(float(objective(rows[i:i+4],False))*len(rows[i:i+4]) for i in range(0,len(rows),4))/len(rows)
base_dev=assess(cached['dev']);base_def=assess(cached['definition_dev'])
protocol={'steps':400,'training':'Shared pointer query/key/gate and positional matrices; both jointly trained backbones preserved.','hint_schedule':'First 100 steps alternating hint/no-hint; next 100 every fourth step hinted; last 200 no hints. Hint reaches only core two.','rehearsal':'Each batch: 3 fact examples, 1 definition. Older factual training examples retained.','selection':'Fresh dev NLL, definition dev NLL no worse than initial*1.15. Zero test gradients/selection.','baseline_dev_nll':base_dev,'baseline_definition_nll':base_def,'deployed':False}
(OUT/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8');print(json.dumps(protocol),flush=True)
params=[]
for n,p in model.named_parameters():
    if n.startswith(allowed):p.requires_grad_(True);params.append(p)
optimizer=torch.optim.AdamW([{'params':[p for n,p in model.named_parameters() if n.startswith(allowed[:3])],'lr':.0003},{'params':model.source_position.parameters(),'lr':.0008}],weight_decay=.001)
best=base_dev;best_state={k:v.clone() for k,v in model.state_dict().items() if k.startswith(allowed)};selected=0;history=[];started=time.monotonic()
for step in range(1,401):
    use_hint=(step<=100 and step%2==0) or (100<step<=200 and step%4==0)
    indices=rng.sample(range(len(facts)),3)
    rows=[cached['hinted' if use_hint else 'facts'][i] for i in indices]+[rng.choice(cached['definitions'])]
    value=objective(rows);optimizer.zero_grad(set_to_none=True)
    if not torch.isfinite(value):raise RuntimeError('Nonfinite rehearsal loss')
    value.backward();torch.nn.utils.clip_grad_norm_(params,1);optimizer.step()
    if step%50==0:
        dl=assess(cached['dev']);dd=assess(cached['definition_dev']);entry={'step':step,'dev_nll':dl,'definition_nll':dd,'seconds':round(time.monotonic()-started,1)};history.append(entry)
        if dl<best and dd<=base_def*1.15:best=dl;selected=step;best_state={k:v.clone() for k,v in model.state_dict().items() if k.startswith(allowed)}
        torch.save(model.checkpoint(cp,step),OUT/'last.pt');torch.save({'step':step,'optimizer':optimizer.state_dict(),'rng':rng.getstate()},OUT/'optimizer.pt')
        (OUT/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8');print(json.dumps(entry),flush=True)
        if dd>base_def*2:print('Stopping: definition regression',flush=True);break
state=model.state_dict();state.update(best_state);model.load_state_dict(state);model.eval()
assert all(torch.equal(v,model.state_dict()[k]) for k,v in immutable.items())
torch.save(model.checkpoint(cp,selected),OUT/'candidate.pt')
groups={'old_errors':f['previous_test'],'fresh_facts':fresh_test,'new_definitions':d['test'],'old_language':d['retention'],'original_sources':old['test'],'original_dev':old['dev'],'dictionary_40':json.loads((W/'full-text-v1/fresh-test.json').read_text(encoding='utf-8'))}
summaries={}
for name,rows in groups.items():
    outputs=[]
    for i,r in enumerate(rows):
        a=model.answer(r['prompt'],max_new_tokens=110)
        outputs.append({**r,**a,'exact':a['text'].strip()==r['answer'].strip()})
        (OUT/(name+'.json')).write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf-8')
        if (i+1)%8==0:print(json.dumps({'group':name,'completed':i+1,'correct':sum(r['exact'] for r in outputs)}),flush=True)
    summaries[name]={'correct':sum(r['exact'] for r in outputs),'n':len(rows)};print(json.dumps({name:summaries[name]}),flush=True)
restored=restore_joint(torch.load(OUT/'candidate.pt',weights_only=True));x,y,p,g,l=pack([fresh_dev[0]])
with torch.inference_mode():assert all(torch.equal(a,b) for a,b in zip(model(x,p,g),restored(x,p,g)))
report={'selected_step':selected,'protocol':protocol,'history':history,'summary':summaries,'backbones_unchanged':True,'roundtrip_exact':True,'evaluation_without_hints':True,'deployed':False}
(OUT/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report['summary']),flush=True)
