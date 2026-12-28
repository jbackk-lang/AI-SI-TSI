"""Learn relative pointer-position matrix, not fixed words or answer templates."""
from pathlib import Path
import ast,copy,hashlib,json,random,re,sys,time
import torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent;sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from question_matrix_dual import restore_question_matrix
from source_spans import SOURCE_PATTERN
conditional='--conditional' in sys.argv
OUT=W/('dual-conditional-source-v1' if conditional else 'dual-pointer-matrix-v1');OUT.mkdir(exist_ok=True)
if (OUT/'protocol.json').exists():raise RuntimeError('Preserve completed or interrupted work')
torch.set_num_threads(2);torch.manual_seed(2026102167)
data=json.loads((W/'dual-correction-curriculum-v1/dataset.json').read_text(encoding='utf-8'))
fresh=json.loads((W/'dual-sync-training-v2/fresh-test.json').read_text(encoding='utf-8'))
for file,names in [('train_error_corrector.py',('fingerprint','pack','generate')),('train_source_feedback.py',('cache','batch_cached','objective','assess'))]:
    tree=ast.parse((W/file).read_text(encoding='utf-8'))
    exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names],type_ignores=[]),'helpers','exec'))
protocol={'steps':400,'trainable':'Learned 64x64 answer-step/source-rank bias, context gate, source-prior gain, source feedback and pointer query/key/gate.','initialization':'Zero positional bias and unit prior gain preserve the previous forward exactly.','not_runtime_word_rules':True,'source_ranks':'Token positions within each structurally declared source. No target labels used at inference.','backbone_reader_and_core_coupling_frozen':True,'selection':'Dev answer NLL; retention <= initial * 1.25; save final separately.','test_used_for_gradients_or_selection':False,'deployed':False}
(OUT/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8');results={}
if conditional:
    protocol.update(steps=200,source_attention_mode='conditional_source',start='Continue the saved learned pointer matrices; normalize positions inside each source before mixing sources.',optimizer_restart='Fresh lower-rate optimizers for the changed attention normalization, matched across both arms.')
    (OUT/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8')
for arm in ['control','coupled']:
    path=W/('dual-pointer-matrix-v1' if conditional else 'dual-source-feedback-v1')/(arm+'.pt');cp=torch.load(path,weights_only=True);model=restore_question_matrix(cp);model.eval();core=model.cores[1];tok=model._tokenizer
    if conditional:model.source_attention_mode='conditional_source'
    pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
    for parameter in model.parameters():parameter.requires_grad_(False)
    allowed=('cores.1.query.','cores.1.key.','cores.1.gate.','source_feedback.','source_position.')
    immutable={k:v.clone() for k,v in model.state_dict().items() if not k.startswith(allowed)}
    cached={k:cache(rows) for k,rows in [('train',data['train']),('dev',data['dev']),('retention',data['retention'])]}
    cached={k:[tuple(v.clone() if isinstance(v,torch.Tensor) else v for v in row) for row in rows] for k,rows in cached.items()}
    baseline={'dev_nll':assess(cached['dev']),'retention_nll':assess(cached['retention'])};print(json.dumps({'arm':arm,'baseline':baseline}),flush=True)
    params=[]
    for name,parameter in model.named_parameters():
        if name.startswith(allowed):parameter.requires_grad_(True);params.append(parameter)
    optimizer=torch.optim.AdamW([
        {'params':[p for n,p in model.named_parameters() if n.startswith(allowed[:3])],'lr':.0001 if conditional else .0002},
        {'params':model.source_feedback.parameters(),'lr':.0005 if conditional else .001},
        {'params':model.source_position.gate.parameters(),'lr':.001 if conditional else .003},
        {'params':[model.source_position.bias_table],'lr':.005 if conditional else .02},
        {'params':[model.source_position.log_prior_gain],'lr':.003 if conditional else .01}],weight_decay=.001)
    rng=random.Random(2026102168);best=baseline['dev_nll'];selected=0;best_state={k:v.clone() for k,v in model.state_dict().items() if k.startswith(allowed)};history=[];started=time.monotonic()
    for step in range(1,(201 if conditional else 401)):
        rows=[cached['train'][i] for i in rng.sample(range(len(cached['train'])),3)]+[rng.choice(cached['retention'])]
        value=objective(rows)
        if not torch.isfinite(value):raise RuntimeError('Nonfinite pointer-matrix loss')
        optimizer.zero_grad(set_to_none=True);value.backward()
        if step==1:
            position_gradient=float(model.source_position.bias_table.grad.norm());assert position_gradient>0
        torch.nn.utils.clip_grad_norm_(params,1);optimizer.step()
        if step%(40 if conditional else 80)==0:
            dl=assess(cached['dev']);rl=assess(cached['retention'])
            if dl<best and rl<=baseline['retention_nll']*1.25:best=dl;selected=step;best_state={k:v.clone() for k,v in model.state_dict().items() if k.startswith(allowed)}
            entry={'step':step,'dev_nll':dl,'retention_nll':rl,'seconds':round(time.monotonic()-started,1),'prior_gain':float(model.source_position.log_prior_gain.detach().exp())};history.append(entry)
            torch.save(model.checkpoint(cp,step),OUT/(arm+'-last.pt'));torch.save({'step':step,'optimizer':optimizer.state_dict(),'python_rng':rng.getstate()},OUT/(arm+'-optimizer.pt'))
            (OUT/(arm+'-history.json')).write_text(json.dumps(history,indent=2),encoding='utf-8');print(json.dumps({'arm':arm,**entry}),flush=True)
            if rl>baseline['retention_nll']*1.5:break
    state=model.state_dict();state.update(best_state);model.load_state_dict(state,strict=True);model.eval()
    assert all(torch.equal(v,model.state_dict()[k]) for k,v in immutable.items())
    torch.save(model.checkpoint(cp,selected),OUT/(arm+'.pt'));outputs={}
    for group,rows in [('previous_test',data['previous_test']),('fresh_test',fresh),('retention',data['retention'])]:
        outputs[group]=generate(rows);(OUT/(arm+'-'+group+'.json')).write_text(json.dumps(outputs[group],ensure_ascii=False,indent=2),encoding='utf-8')
    x,y,p,g,l=pack([data['dev'][0]]);restored=restore_question_matrix(torch.load(OUT/(arm+'.pt'),weights_only=True))
    with torch.inference_mode():assert all(torch.equal(a,b) for a,b in zip(core(x,p,g),restored.cores[1](x,p,g)))
    results[arm]={'selected_step':selected,'baseline':baseline,'history':history,'position_gradient':position_gradient,'frozen_weights_unchanged':True,'roundtrip_exact':True,'summary':{k:{'correct':sum(r['exact'] for r in rows),'source_correct':sum(r['selected_source']==int(r.get('expected_source','S0')[1:]) for r in rows),'n':len(rows)} for k,rows in outputs.items()}}
    (OUT/'partial.json').write_text(json.dumps(results,indent=2),encoding='utf-8');print(json.dumps({'arm':arm,'selected':selected,'summary':results[arm]['summary']}),flush=True)
(OUT/'report.json').write_text(json.dumps({'protocol':protocol,'results':results,'deployed':False},indent=2),encoding='utf-8')
