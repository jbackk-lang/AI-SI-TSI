from pathlib import Path
import json,hashlib,random,torch
from torch.nn import functional as F
from system import TSISystem
ROOT=Path(__file__).parent;STORE=ROOT/'artifacts/natural_long_fit_probe';OUT=ROOT.parents[1]/'outputs/TSI_NATURALNY_DLUGI_DOPASOWANIE.json'
if STORE.exists() or OUT.exists():raise RuntimeError('Existing probe; inspect before duplicate')
STORE.mkdir();torch.set_num_threads(1);torch.manual_seed(392871);random.seed(392871)
source=ROOT/'artifacts/best/word_operator_control_50.pt';sha=hashlib.sha256(source.read_bytes()).hexdigest();sourcecp=torch.load(source,weights_only=True)
rows=torch.load(ROOT/'artifacts/natural_context_position_training/rows.pt',weights_only=True)['rows']
train=[r for r in rows if r['group']=='familyA_long' and int(r['pair_id'].rsplit('_',1)[1])>=2]
held=[r for r in rows if r['group']=='familyA_long' and int(r['pair_id'].rsplit('_',1)[1])<2]
old=[r for r in rows if r['group']=='plain']
torch.save(dict(training=train,held=held,old=old,source_sha=sha),STORE/'fixed_data.pt')
initial_rng=torch.get_rng_state();initial_python=random.getstate()
def targets(rows,tokens):
 args=[]
 for r,t in zip(rows,tokens):
  ids=[]
  for a,b in [r['spans'][:2],r['spans'][2:]]:
   matches=[i for i,(_,x,y) in enumerate(t) if x==a and y==b+1];assert len(matches)==1;ids.append(matches[0])
  args.append(ids)
 g=torch.tensor([r['operator'] for r in rows]);a=torch.tensor(args);m=torch.ones_like(a,dtype=torch.bool);m[(g==0)|(g==6),1]=False
 return g,a,m
def evaluate(model):
 metrics={}
 with torch.no_grad():
  for name,data in [('fit',train),('held_names',held),('known_plain',old)]:
   o,p,t=model([r['text'] for r in data]);g,a,m=targets(data,t);op=o.argmax(-1)==g;arg=((p.argmax(-1)==a)|~m).all(-1)
   metrics[name]=dict(n=len(data),operator=int(op.sum()),arguments=int(arg.sum()),exact=int((op&arg).sum()))
 return metrics
report=dict(scope='Diagnostic fixed-set fit ONLY. NEVER DEPLOY micro-checkpoints; no replay guard and may forget other skills. Held names within existing TRAIN corpus, not final heldout.',source_sha=sha,arms={})
for arm in ['native_heads','context_only']:
 model=TSISystem(source).language
 for p in model.parameters():p.requires_grad_(False)
 modules=[model.operator,model.arguments] if arm=='native_heads' else [model.context]
 for module in modules:
  for p in module.parameters():p.requires_grad_(True)
 frozen={k:v.clone() for k,v in model.state_dict().items() if not(k.startswith(('operator.','arguments.')) if arm=='native_heads' else k.startswith('context.'))}
 params=[p for p in model.parameters() if p.requires_grad];opt=torch.optim.AdamW(params,lr=.0003)
 torch.set_rng_state(initial_rng);random.setstate(initial_python);dest=STORE/arm;dest.mkdir()
 checks=[dict(step=0,metrics=evaluate(model))]
 for step in range(1,31):
  opt.zero_grad();o,p,t=model([r['text'] for r in train]);g,a,m=targets(train,t);loss=F.cross_entropy(o,g)+F.cross_entropy(p.reshape(-1,p.shape[-1])[m.reshape(-1)],a.reshape(-1)[m.reshape(-1)])
  assert torch.isfinite(loss);loss.backward();assert all(p.grad is None or torch.isfinite(p.grad).all() for p in model.parameters());torch.nn.utils.clip_grad_norm_(params,1);opt.step();assert all(torch.isfinite(p).all() for p in model.parameters());assert all(torch.equal(model.state_dict()[k],v) for k,v in frozen.items())
  path=dest/f'step_{step}.pt';tmp=path.with_suffix('.tmp')
  torch.save(dict(model_kind='word_lexical_attention',weights=model.trainable_state(),optimizer=opt.state_dict(),torch_rng=torch.get_rng_state(),rng=random.getstate(),step=step,next_index=step,base_sha=sourcecp['base_sha'],source_sha=sha,last_batch=train,diagnostic_only_never_deploy=True,trainable_arm=arm,trainable_parameters=sum(p.numel() for p in params),optimizer_initialization='fresh AdamW BOTH exact trainable one group, source optimizer preserved in source checkpoint',frozen_parts_bitwise_unchanged=True),tmp);tmp.replace(path)
  if step%10==0:checks.append(dict(step=step,loss=float(loss.detach()),metrics=evaluate(model)));print(arm,step,checks[-1]['metrics'],flush=True)
 report['arms'][arm]=dict(parameters=sum(p.numel() for p in params),checks=checks)
 OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
assert hashlib.sha256(source.read_bytes()).hexdigest()==sha
