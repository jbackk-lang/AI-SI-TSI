"""Learn source-to-decoder feedback and pointer alignment using training targets only."""
from pathlib import Path
import ast,copy,hashlib,json,random,re,sys,time
import torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent;sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from question_matrix_dual import restore_question_matrix
from source_spans import SOURCE_PATTERN
OUT=W/'dual-source-feedback-v1';OUT.mkdir(exist_ok=True)
if (OUT/'protocol.json').exists():raise RuntimeError('Preserve existing work')
torch.set_num_threads(2);torch.manual_seed(2026102161)
data=json.loads((W/'dual-correction-curriculum-v1/dataset.json').read_text(encoding='utf-8'))
fresh=json.loads((W/'dual-sync-training-v2/fresh-test.json').read_text(encoding='utf-8'))
tree=ast.parse((W/'train_error_corrector.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('fingerprint','pack','generate')],type_ignores=[]),'helpers','exec'))
protocol={'steps':200,'trainable':'Second pointer query/key/gate and new source-probability-to-decoder projection.','frozen':'Both backbone representations, source selection matrices, learned first-to-second strength, router.','auxiliary_supervision':'Attention mass on training target tokens inside the correct training source; copy gate targets only for copyable training tokens. Gold never supplied at inference.','weights':{'pointer_alignment':.2,'copy_gate':.1},'selection':'Dev answer NLL with retention NLL <= initial * 1.25; all last weights also saved.','test_used_for_gradients_or_selection':False,'deployed':False}
(OUT/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8')
@torch.inference_mode()
def cache(rows):
    result=[]
    for start in range(0,len(rows),4):
        batchrows=rows[start:start+4];x,y,p,g,label=pack(batchrows)
        _,h,q,source,present,old=model.reader_features(x,p,g)
        sel=model.question_reader(q,source,present,old)
        for i,row in enumerate(batchrows):
            length=len(pack([row])[0][0]);result.append((x[i,:length].clone(),y[i,:length].clone(),g[i,:length].clone(),h[i,:length].clone(),sel[i].clone(),int(label[i])))
    return result
def batch_cached(rows):
    n=max(len(r[0]) for r in rows);b=len(rows);x=torch.full((b,n),pad,dtype=torch.long);y=torch.full_like(x,-100);g=torch.zeros_like(x);h=torch.zeros(b,n,core.width)
    for i,r in enumerate(rows):
        length=len(r[0]);x[i,:length]=r[0];y[i,:length]=r[1];g[i,:length]=r[2];h[i,:length]=r[3]
    return x,y,g,h,torch.stack([r[4] for r in rows]),torch.tensor([r[5] for r in rows])
def objective(rows,auxiliary=True):
    x,y,g,h,sel,label=batch_cached(rows)
    prefixes=(y!=-100).long().argmax(-1)+1
    lp,_,aux=model.source_decode(h,sel,x,g,prefixes=prefixes,return_aux=True)
    nll=F.nll_loss(lp.flatten(0,1),y.flatten(),ignore_index=-100)
    if not auxiliary:return nll
    valid=y!=-100;correct_keys=(g==label[:,None])&(g>0)
    matches=(aux['values'][:,None,:]==y[:,:,None])&correct_keys[:,None,:]
    copyable=matches.any(-1)&valid
    ptr=-(aux['attention']*matches).sum(-1).clamp_min(1e-9).log()[copyable].mean() if copyable.any() else nll*0
    weight=aux['copy_weight'].squeeze(-1).clamp(1e-6,1-1e-6)
    gate=F.binary_cross_entropy(weight[valid],copyable.float()[valid])
    return nll+.2*ptr+.1*gate
@torch.inference_mode()
def assess(rows):return sum(float(objective(rows[i:i+4],False))*len(rows[i:i+4]) for i in range(0,len(rows),4))/len(rows)
results={}
for arm in ['control','coupled']:
    path=W/'dual-question-matrix-v2'/(arm+'.pt');cp=torch.load(path,weights_only=True);model=restore_question_matrix(cp);model.eval();core=model.cores[1];tok=model._tokenizer
    pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
    for parameter in model.parameters():parameter.requires_grad_(False)
    allowed=('cores.1.query.','cores.1.key.','cores.1.gate.','source_feedback.')
    immutable={k:v.clone() for k,v in model.state_dict().items() if not k.startswith(allowed)}
    cached={k:cache(rows) for k,rows in [('train',data['train']),('dev',data['dev']),('retention',data['retention'])]}
    # Turn inference tensors into ordinary frozen training constants.
    cached={k:[tuple(v.clone() if isinstance(v,torch.Tensor) else v for v in row) for row in rows] for k,rows in cached.items()}
    print(json.dumps({'arm':arm,'cached_training':len(cached['train'])}),flush=True)
    baseline={'dev_nll':assess(cached['dev']),'retention_nll':assess(cached['retention'])}
    params=[]
    for name,parameter in model.named_parameters():
        if name.startswith(allowed):parameter.requires_grad_(True);params.append(parameter)
    optimizer=torch.optim.AdamW([{'params':[p for n,p in model.named_parameters() if n.startswith(allowed[:-1])],'lr':.0005},{'params':model.source_feedback.parameters(),'lr':.003}],weight_decay=.001)
    rng=random.Random(2026102162);best=baseline['dev_nll'];selected=0;best_state={k:v.clone() for k,v in model.state_dict().items() if k.startswith(allowed)};history=[];started=time.monotonic()
    for step in range(1,201):
        rows=[cached['train'][i] for i in rng.sample(range(len(cached['train'])),3)]+[rng.choice(cached['retention'])]
        value=objective(rows)
        if not torch.isfinite(value):raise RuntimeError('Nonfinite decoder objective')
        optimizer.zero_grad(set_to_none=True);value.backward()
        if step==1:
            feedback_gradient=float(model.source_feedback.weight.grad.norm());assert feedback_gradient>0
        torch.nn.utils.clip_grad_norm_(params,1);optimizer.step()
        if step%40==0:
            dl=assess(cached['dev']);rl=assess(cached['retention'])
            if dl<best and rl<=baseline['retention_nll']*1.25:
                best=dl;selected=step;best_state={k:v.clone() for k,v in model.state_dict().items() if k.startswith(allowed)}
            entry={'step':step,'dev_nll':dl,'retention_nll':rl,'seconds':round(time.monotonic()-started,1)};history.append(entry)
            torch.save(model.checkpoint(cp,step),OUT/(arm+'-last.pt'));torch.save({'step':step,'optimizer':optimizer.state_dict(),'python_rng':rng.getstate()},OUT/(arm+'-optimizer.pt'))
            (OUT/(arm+'-history.json')).write_text(json.dumps(history,indent=2),encoding='utf-8');print(json.dumps({'arm':arm,**entry}),flush=True)
            if rl>baseline['retention_nll']*1.5:break
    state=model.state_dict();state.update(best_state);model.load_state_dict(state,strict=True);model.eval()
    assert all(torch.equal(v,model.state_dict()[k]) for k,v in immutable.items())
    torch.save(model.checkpoint(cp,selected),OUT/(arm+'.pt'))
    outputs={}
    for group,rows in [('previous_test',data['previous_test']),('fresh_test',fresh),('retention',data['retention'])]:
        outputs[group]=generate(rows);(OUT/(arm+'-'+group+'.json')).write_text(json.dumps(outputs[group],ensure_ascii=False,indent=2),encoding='utf-8')
    x,y,p,g,l=pack([data['dev'][0]]);restored=restore_question_matrix(torch.load(OUT/(arm+'.pt'),weights_only=True))
    with torch.inference_mode():assert all(torch.equal(a,b) for a,b in zip(core(x,p,g),restored.cores[1](x,p,g)))
    results[arm]={'selected_step':selected,'baseline':baseline,'history':history,'feedback_gradient':feedback_gradient,'frozen_weights_unchanged':True,'roundtrip_exact':True,'summary':{k:{'correct':sum(r['exact'] for r in rows),'source_correct':sum(r['selected_source']==int(r.get('expected_source','S0')[1:]) for r in rows),'n':len(rows)} for k,rows in outputs.items()}}
    (OUT/'partial.json').write_text(json.dumps(results,indent=2),encoding='utf-8');print(json.dumps({'arm':arm,'selected':selected,'summary':results[arm]['summary']}),flush=True)
(OUT/'report.json').write_text(json.dumps({'protocol':protocol,'results':results,'deployed':False},indent=2),encoding='utf-8')
