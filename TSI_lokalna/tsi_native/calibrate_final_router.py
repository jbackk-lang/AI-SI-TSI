"""Make trained improvements available through normal, automatic one-core routing."""
from pathlib import Path
import ast,copy,hashlib,json,random,re,sys,torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent;sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from question_matrix_dual import restore_question_matrix
from source_spans import SOURCE_PATTERN
OUT=W/'dual-final-router-v1';OUT.mkdir(exist_ok=True)
if (OUT/'report.json').exists():raise RuntimeError('Preserve completed calibration')
torch.set_num_threads(2);torch.manual_seed(2026102171)
data=json.loads((W/'dual-correction-curriculum-v1/dataset.json').read_text(encoding='utf-8'))
tree=ast.parse((W/'train_error_corrector.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('pack',)],type_ignores=[]),'packing','exec'))
@torch.inference_mode()
def cache(rows):
    feats=[];costs=[]
    for start in range(0,len(rows),4):
        x,y,p,g,label=pack(rows[start:start+4]);result=[c(x,p,g) for c in model.cores];query=torch.arange(len(p))
        first=[r[0][query,p-1] for r in result]
        feature=torch.cat([r[1].softmax(-1) for r in result]+[-(v.exp()*v).sum(-1,keepdim=True) for v in first],-1)
        losses=[]
        for lp,sel in result:
            nll=F.nll_loss(lp.flatten(0,1),y.flatten(),ignore_index=-100,reduction='none').view_as(y)
            losses.append(nll.sum(-1)/(y!=-100).sum(-1)+.5*F.cross_entropy(sel,label,reduction='none'))
        feats.append(feature);costs.append(torch.stack(losses,-1))
    return torch.cat(feats),torch.cat(costs)
results={}
for arm in ['control','coupled']:
    path=W/'dual-conditional-source-v1'/(arm+'.pt');cp=torch.load(path,weights_only=True);model=restore_question_matrix(cp);model.eval();tok=model._tokenizer
    pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
    for parameter in model.parameters():parameter.requires_grad_(False)
    immutable={k:v.clone() for k,v in model.state_dict().items() if not k.startswith('router.')}
    tf,tl=cache(data['train']);df,dl=cache(data['dev']);rf,rl=cache(data['retention'])
    # Clone outside inference mode before fitting the router.
    tf,tl,df,dl,rf,rl=[v.clone() for v in [tf,tl,df,dl,rf,rl]]
    # Prefix-only equivalence: answer suffix cannot influence router features.
    x,y,p,g,label=pack([data['dev'][0]])
    with torch.inference_mode():
        full=[c(x,p,g) for c in model.cores];prefix=[c(x[:,:int(p[0])],p,g[:,:int(p[0])]) for c in model.cores]
        assert all(torch.allclose(a[0][:,int(p[0])-1],b[0][:,-1],atol=1e-5) and torch.allclose(a[1],b[1],atol=1e-5) for a,b in zip(full,prefix))
    train_features=torch.cat((tf,rf.repeat(4,1)));train_losses=torch.cat((tl,rl.repeat(4,1)));targets=train_losses.argmin(-1)
    def metric():
        with torch.no_grad():
            d=model.router(df).argmax(-1);r=model.router(rf).argmax(-1)
            return {'dev_cost':float(dl[torch.arange(len(dl)),d].mean()),'retention_cost':float(rl[torch.arange(len(rl)),r].mean()),'dev_routes':d.tolist(),'retention_routes':r.tolist()}
    baseline=metric();best=baseline['dev_cost'];selected=0;best_state=copy.deepcopy(model.router.state_dict());history=[]
    for parameter in model.router.parameters():parameter.requires_grad_(True)
    optimizer=torch.optim.AdamW(model.router.parameters(),lr=.003,weight_decay=.001)
    for step in range(1,501):
        torch.manual_seed(2026102172+step);ids=torch.randperm(len(train_features))[:32]
        value=F.cross_entropy(model.router(train_features[ids]),targets[ids]);optimizer.zero_grad(set_to_none=True);value.backward();optimizer.step()
        if step%50==0:
            entry={'step':step,**metric()};history.append(entry)
            if entry['dev_cost']<best-1e-7 and entry['retention_cost']<=baseline['retention_cost']*1.15:
                selected=step;best=entry['dev_cost'];best_state=copy.deepcopy(model.router.state_dict())
    model.router.load_state_dict(best_state)
    assert all(torch.equal(v,model.state_dict()[k]) for k,v in immutable.items())
    payload=model.checkpoint(cp,cp['step']);payload['router_calibration_steps']=selected;payload['deployed']=False;torch.save(payload,OUT/(arm+'.pt'))
    results[arm]={'selected_step':selected,'baseline':baseline,'after':metric(),'history':history,'non_router_weights_unchanged':True,'router_features_independent_of_answer_suffix':True,'training_best_core_counts':[int((targets==i).sum()) for i in [0,1]],'test_used_for_gradients_or_selection':False}
    (OUT/'partial.json').write_text(json.dumps(results,indent=2),encoding='utf-8');print(json.dumps({'arm':arm,'selected_step':selected,'after':metric()}),flush=True)
(OUT/'report.json').write_text(json.dumps({'results':results,'deployed':False,'scope':'Source-module routing calibration on training cases only. Held-out responses must be verified through the public answer method without forcing a half.'},indent=2),encoding='utf-8')
