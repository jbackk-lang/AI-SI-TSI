"""Balanced neural source-head calibration inside each already trained core."""
from pathlib import Path
import ast,copy,hashlib,json,random,re,sys,time
import torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent;sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from dual_core import restore_dual
from synchronized_dual import restore_synchronized
from source_spans import SOURCE_PATTERN
OUT=W/'dual-sync-source-head-v1';OUT.mkdir(exist_ok=True)
if (OUT/'protocol.json').exists():raise RuntimeError('Preserve existing work')
torch.set_num_threads(2);torch.manual_seed(2026102151)
data=json.loads((W/'dual-correction-curriculum-v1/dataset.json').read_text(encoding='utf-8'))
phase=W/'dual-sync-training-v2'
if not (phase/'report.json').exists():raise RuntimeError('Finish paired backbone training first')
fresh=json.loads((phase/'fresh-test.json').read_text(encoding='utf-8'))
tree=ast.parse((W/'train_error_corrector.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('fingerprint','pack','generate')],type_ignores=[]),'helpers','exec'))
protocol={'steps':400,'calibrated_modules':['second.select_query','second.select_key','second.none'],'backbones_bridge_router_and_first_core_frozen':True,'source_classification_only_not_full_core_training':True,'labels':'Expected source identifiers of explicit training facts; no test answers used.','selection':'Development source cross entropy, retention source CE <= initial + 0.10','same_minibatches':True,'deployed':False}
(OUT/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8')
@torch.inference_mode()
def features(rows):
    allq=[];allpooled=[];allpresent=[];labels=[]
    for start in range(0,len(rows),4):
        batchrows=rows[start:start+4];x,y,p,g,label=pack(batchrows)
        # Prefixes only; explicitly replace answer suffixes by PAD.
        n=int(p.max());x=x[:,:n].clone();g=g[:,:n].clone()
        for i,length in enumerate(p.tolist()):x[i,length:]=pad;g[i,length:]=0
        _,h=core.represent(x,p,g)
        q=h[torch.arange(len(batchrows)),p-1]
        present=torch.stack([(g==i).any(-1) for i in (1,2)],-1)
        pooled=torch.stack([(h*(g==i).float()[:,:,None]).sum(1)/(g==i).sum(1).clamp_min(1)[:,None] for i in (1,2)],1)
        allq.append(q);allpooled.append(pooled);allpresent.append(present);labels.append(label)
    return tuple(torch.cat(v) for v in (allq,allpooled,allpresent,labels))
def classify(values,indices=None):
    q,pooled,present,label=values
    if indices is not None:q,pooled,present,label=[v[indices] for v in values]
    select=(core.select_query(q)[:,None]*core.select_key(pooled)).sum(-1)/core.width**.5
    logits=torch.cat((core.none(q),select.masked_fill(~present,-1e4)),-1)
    return F.cross_entropy(logits,label),int((logits.argmax(-1)==label).sum()),len(label)
results={}
for arm in ['control','coupled']:
    cp=torch.load(phase/(arm+'-last.pt'),weights_only=True)
    model=restore_synchronized(cp) if arm=='coupled' else restore_dual(cp);core=model.cores[1];tok=model._tokenizer
    pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
    for p in model.parameters():p.requires_grad_(False)
    model.eval();before=fingerprint(model);allowed=('select_query.','select_key.','none.')
    immutable={k:v.clone() for k,v in model.state_dict().items() if not any(k.startswith('cores.1.'+prefix) for prefix in allowed)}
    cached={k:features(rows) for k,rows in [('train',data['train']),('dev',data['dev']),('retention',data['retention'])]}
    print(json.dumps({'arm':arm,'features_cached':True}),flush=True)
    # Verify the cached head calculation equals the complete core source head.
    row=data['dev'][0];x,y,p,g,l=pack([row])
    with torch.inference_mode():
        _,selection=core(x,p,g);ce0=F.cross_entropy(selection,l)
        ce1,_,_=classify(tuple(v[:1] for v in cached['dev']))
        assert torch.allclose(ce0,ce1,atol=1e-5)
    # Cached tensors from inference mode must become ordinary constant tensors.
    cached={k:tuple(v.clone() for v in values) for k,values in cached.items()}
    headparams=[p for n,p in core.named_parameters() if n.startswith(allowed)]
    for p in headparams:p.requires_grad_(True)
    optimizer=torch.optim.AdamW(headparams,lr=.0005,weight_decay=.01);rng=random.Random(2026102152)
    with torch.no_grad():initial_ret=float(classify(cached['retention'])[0]);best=float(classify(cached['dev'])[0])
    selected=0
    best_state={n:p.detach().clone() for n,p in core.named_parameters() if n.startswith(allowed)};history=[]
    for step in range(1,401):
        ti=rng.sample(range(len(data['train'])),12);ri=[rng.randrange(len(data['retention'])) for _ in range(4)]
        value=.75*classify(cached['train'],ti)[0]+.25*classify(cached['retention'],ri)[0]
        optimizer.zero_grad(set_to_none=True);value.backward();torch.nn.utils.clip_grad_norm_(headparams,1);optimizer.step()
        if step%40==0:
            with torch.no_grad():
                dev,correct,n=classify(cached['dev']);ret,rc,rn=classify(cached['retention'])
                if float(dev)<best and float(ret)<=initial_ret+.10:
                    best=float(dev);selected=step;best_state={name:p.detach().clone() for name,p in core.named_parameters() if name.startswith(allowed)}
                entry={'step':step,'dev_ce':float(dev),'dev_correct':correct,'dev_n':n,'retention_ce':float(ret),'retention_correct':rc};history.append(entry)
    with torch.no_grad():
        for n,p in core.named_parameters():
            if n in best_state:p.copy_(best_state[n])
    assert all(torch.equal(v,model.state_dict()[k]) for k,v in immutable.items())
    payload=model.checkpoint(cp,selected);payload['source_head_calibration']={'selected_step':selected,'backbone_frozen':True,'deployed':False};torch.save(payload,OUT/(arm+'.pt'))
    outputs={}
    for group,rows in [('previous_test',data['previous_test']),('fresh_test',fresh),('retention',data['retention'])]:
        outputs[group]=generate(rows);(OUT/(arm+'-'+group+'.json')).write_text(json.dumps(outputs[group],ensure_ascii=False,indent=2),encoding='utf-8')
    results[arm]={'selected_step':selected,'history':history,'non_head_weights_unchanged':True,'head_parameters':sum(p.numel() for p in headparams),'summary':{group:{'correct':sum(r['exact'] for r in rows),'source_correct':sum(r['selected_source']==int(r.get('expected_source','S0')[1:]) for r in rows),'n':len(rows)} for group,rows in outputs.items()}}
    (OUT/'partial.json').write_text(json.dumps(results,indent=2),encoding='utf-8');print(json.dumps({'arm':arm,'selected_step':selected,'summary':results[arm]['summary']}),flush=True)
(OUT/'report.json').write_text(json.dumps({'protocol':protocol,'results':results,'deployed':False},indent=2),encoding='utf-8')
