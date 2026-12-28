from pathlib import Path
import json,random,hashlib,torch
from torch import nn
from system import TSISystem
ROOT=Path(__file__).parent;OUT=ROOT.parents[1]/'outputs/TSI_KORPUS_LINIOWY_PROBE.json';STORE=ROOT/'artifacts/body_linear_probe'
if OUT.exists() or STORE.exists():raise RuntimeError('Existing run; inspect instead of duplicate')
STORE.mkdir();torch.set_num_threads(1);torch.manual_seed(391827);random.seed(391827)
source=ROOT/'artifacts/best/word_operator_control_50.pt';sha=hashlib.sha256(source.read_bytes()).hexdigest()
rows=torch.load(ROOT/'artifacts/context_components_clean_training/rows.pt',weights_only=True)['rows']
plain={r['pair_id']:r for r in rows if r['group']=='plain'}
model=TSISystem(source).language
for p in model.parameters():p.requires_grad_(False)
snapshot={k:v.clone() for k,v in model.state_dict().items()}
features=[];labels=[];sets=[];ranges=[];token_groups=[]
with torch.no_grad():
 for begin in range(0,len(rows),64):
  batch=rows[begin:begin+64];_,_,tokens=model([r['text'] for r in batch]);h=model.context_states['sequence']
  for j,r in enumerate(batch):
   body=plain[r['pair_id']]['text'];start=r['text'].index(body);end=start+len(body);group=r['group']
   heldname=int(r['pair_id'].rsplit('_',1)[1])<2
   parts=group.split('_');heldcombo=parts[0]=='both' and parts[1]==parts[2]
   split='held_names' if heldname else 'held_combo' if heldcombo else 'train'
   offset=len(labels);n=len(tokens[j])
   features.extend(h[j,:n].clone());labels.extend(int(a>=start and b<=end) for _,a,b in tokens[j]);sets.extend([split]*n);ranges.append((offset,offset+n,split));token_groups.extend([group]*n)
x=torch.stack(features);y=torch.tensor(labels,dtype=torch.float32);assert torch.isfinite(x).all()
train=torch.tensor([s=='train' for s in sets])
cache=dict(features=x,labels=y,splits=sets,row_ranges=ranges,rows=rows,source_sha=sha,scope='TRAIN-only frozen representation cache; labels from saved paired rendering')
torch.save(cache,STORE/'training_cache.pt')
probe=nn.Linear(128,1);opt=torch.optim.AdamW(probe.parameters(),lr=.01)
pos_weight=(1-y[train]).sum()/y[train].sum()
checks=[]
def evaluate():
 with torch.no_grad():pred=probe(x).squeeze(-1)>=0
 out={}
 for split in ['train','held_names','held_combo']:
  mask=torch.tensor([s==split for s in sets]);gold=y.bool();tp=int((pred&gold&mask).sum());fp=int((pred&~gold&mask).sum());fn=int((~pred&gold&mask).sum())
  selected=[(a,b) for a,b,s in ranges if s==split]
  out[split]=dict(tokens=int(mask.sum()),rows=len(selected),token_accuracy=float((pred[mask]==gold[mask]).float().mean()),body_precision=tp/max(1,tp+fp),body_recall=tp/max(1,tp+fn),exact_rows=sum(bool((pred[a:b]==gold[a:b]).all()) for a,b in selected))
 return out
checks.append(dict(step=0,metrics=evaluate()))
for step in range(1,31):
 opt.zero_grad();loss=nn.functional.binary_cross_entropy_with_logits(probe(x[train]).squeeze(-1),y[train],pos_weight=pos_weight)
 assert torch.isfinite(loss);loss.backward();assert all(torch.isfinite(p.grad).all() for p in probe.parameters());opt.step();assert all(torch.isfinite(p).all() for p in probe.parameters())
 path=STORE/f'step_{step}.pt';tmp=path.with_suffix('.tmp')
 torch.save(dict(model_kind='diagnostic_body_linear_probe_ONLY',weights=probe.state_dict(),optimizer=opt.state_dict(),torch_rng=torch.get_rng_state(),rng=random.getstate(),step=step,next_index=step,source_sha=sha,cache_file=str(STORE/'training_cache.pt'),loss=float(loss),train_token_indices=train.nonzero().flatten(),threshold=0.,base_unchanged=True),tmp);tmp.replace(path)
 if step%10==0:checks.append(dict(step=step,metrics=evaluate()))
assert all(torch.equal(v,snapshot[k]) for k,v in model.state_dict().items());assert hashlib.sha256(source.read_bytes()).hexdigest()==sha
report=dict(scope='Diagnostic ONLY, not inference/parser improvement. 30 fixed steps; threshold logit0 fixed before evaluation; held names and frame combinations within existing TRAIN corpus, NOT final external heldout.',source_sha=sha,probe_parameters=129,parser_bitwise_unchanged=True,checks=checks)
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(checks[-1]),flush=True)
