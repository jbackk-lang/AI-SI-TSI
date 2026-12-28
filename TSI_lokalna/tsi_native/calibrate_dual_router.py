"""Learn a prefix-only router from per-core training errors; no forced balance."""
from pathlib import Path
import ast,copy,hashlib,json,re,sys,torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent;OUT=W/'dual-core-v1'
if (OUT/'router-calibration.json').exists():raise RuntimeError('Preserve calibration')
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from dual_core import restore_dual
torch.set_num_threads(1);torch.manual_seed(2026102112)
cp=torch.load(OUT/'dual.pt',weights_only=True);model=restore_dual(cp);tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
tree=ast.parse((W/'train_full_text.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('encode','batch')],type_ignores=[]),'packing','exec'))
data=json.loads((OUT/'dataset.json').read_text(encoding='utf-8'))
def swap(s):return s.replace('[S1]','[TMP]').replace('[S2]','[S1]').replace('[TMP]','[S2]')
train=[]
for kind in ['dialogue_grounded','source_definition']:
    for row in [r for r in data['train_base'] if r.get('kind')==kind][:20]:
        train.extend([row,{**row,'prompt':swap(row['prompt']),'answer':swap(row['answer']),'expected_source':'S2' if row['expected_source']=='S1' else 'S1'}])
assert not {r['prompt'] for r in train}&{r['prompt'] for r in data['dev']+data['test']}
@torch.inference_mode()
def cache(rows):
    features=[];losses=[]
    for row in rows:
        x,y,p,g,label=batch([(row,encode(row))]);result=[c(x,p,g) for c in model.cores]
        first=[r[0][0,int(p[0])-1] for r in result]
        feature=torch.cat([r[1][0].softmax(-1) for r in result]+[-(v.exp()*v).sum().reshape(1) for v in first])
        scores=torch.stack([F.nll_loss(r[0].flatten(0,1),y.flatten(),ignore_index=-100)+.5*F.cross_entropy(r[1],label) for r in result])
        features.append(feature);losses.append(scores)
    return torch.stack(features).clone(),torch.stack(losses).clone()
xf,yl=cache(train);df,dl=cache(data['dev'])
# inference-mode cached tensors become normal detached training inputs.
xf=xf.clone();yl=yl.clone();df=df.clone();dl=dl.clone()
before=copy.deepcopy(model.router.state_dict())
def metric():
    with torch.no_grad():
        chosen=model.router(df).argmax(-1);cost=dl[torch.arange(len(dl)),chosen].mean()
        return {'mean_chosen_development_loss':float(cost),'routes':chosen.tolist(),'oracle_best_routes':dl.argmin(-1).tolist()}
baseline=metric();best=baseline['mean_chosen_development_loss'];selected=0;best_state=before;history=[]
optimizer=torch.optim.Adam(model.router.parameters(),lr=.002)
target=yl.argmin(-1)
for step in range(1,301):
    ids=torch.randperm(len(xf))[:32];loss=F.cross_entropy(model.router(xf[ids]),target[ids])
    optimizer.zero_grad(set_to_none=True);loss.backward();optimizer.step()
    if step%50==0:
        result=metric();result['step']=step;history.append(result)
        if result['mean_chosen_development_loss']<best-1e-7:best=result['mean_chosen_development_loss'];selected=step;best_state=copy.deepcopy(model.router.state_dict())
model.router.load_state_dict(best_state);after=metric()
if selected:
    original=OUT/'dual.pt';backup=OUT/'dual-before-router-calibration.pt'
    backup.write_bytes(original.read_bytes())
    cp['weights']=model.state_dict();cp['router_calibration_steps']=selected
    torch.save(cp,original)
report={'train_rows':len(train),'train_better_core_counts':[int((target==i).sum()) for i in [0,1]],'baseline':baseline,'after':after,'selected_router_steps':selected,'history':history,'prefix_features_only':True,'inference_does_not_see_targets':True,'core_weights_frozen_during_calibration':True,'forced_balance':False,'test_used_for_selection':False,'scope':'Extra selector-only training on errors from frozen cores. No manual roles; development routing loss selects the update. Not a pure equal-update capacity comparison after this optional calibration.'}
(OUT/'router-calibration.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
