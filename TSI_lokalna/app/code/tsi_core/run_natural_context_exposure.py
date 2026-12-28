from pathlib import Path
import random,json,hashlib,torch
from torch.nn import functional as F
from system import TSISystem
ROOT=Path(__file__).parent;STORE=ROOT/'artifacts/natural_context_exposure'
if STORE.exists():raise RuntimeError('Run exists; inspect before resume')
STORE.mkdir();torch.set_num_threads(1);random.seed(713928);torch.manual_seed(713928)
source=ROOT/'artifacts/best/word_operator_control_50.pt';sha=hashlib.sha256(source.read_bytes()).hexdigest()
clean=torch.load(ROOT/'artifacts/natural_context_position_training/rows.pt',weights_only=True)['rows']
old=torch.load(ROOT/'artifacts/footer_contrast_training/rows.pt',weights_only=True)['rows']
plain={r['pair_id']:r for r in clean if r['group']=='plain'}
held=[];train=[]
for r in clean:
 group=r['group'].split('_');reserved=int(r['pair_id'].rsplit('_',1)[1])<2
 (held if reserved else train).append(r)
heldnames={r['text'][a:b+1] for r in held if int(r['pair_id'].rsplit('_',1)[1])<2 for a,b in [r['spans'][:2],r['spans'][2:]]}
old=[r for r in old if not any(r['text'][a:b+1] in heldnames for a,b in [r['spans'][:2],r['spans'][2:]])]
lookup={(r['pair_id'],r['group']):r for r in train};pairids=sorted({r['pair_id'] for r in train});schedule=[]
for step in range(20):
 shared=random.sample(old,32);control=[];longer=[]
 for j in range(32):
  pair=random.choice(pairids);family=random.choice(['familyA','familyB']);short=random.choice(['short','medium'])
  control.append(lookup[(pair,family+'_'+short)])
  longer.append(lookup[(pair,family+'_long')] if j%2==0 else lookup[(pair,family+'_'+short)])
 schedule.append({'control':control+shared,'long_context':longer+shared})

torch.save(dict(batches=schedule,held=held,source_sha=sha),STORE/'schedule.pt')
names={r['text'][a:b+1] for batches in schedule for batch in batches.values() for r in batch for a,b in [r['spans'][:2],r['spans'][2:]]};assert not names&heldnames
(STORE/'training_names_seen.json').write_text(json.dumps(sorted(names)),encoding='utf-8')
teacher=TSISystem(source).language
for p in teacher.parameters():p.requires_grad_(False)
teacher.eval();references={}
with torch.no_grad():
 items=list(plain.values())
 for start in range(0,len(items),64):
  batch=items[start:start+64];_,_,t=teacher([r['text'] for r in batch]);h=teacher.context_states['sequence']
  for j,r in enumerate(batch):references[r['pair_id']]=h[j,:len(t[j])].clone()
initial_rng=torch.get_rng_state();initial_python=random.getstate()
def targets(rows,tokens):
 vals=[]
 for r,t in zip(rows,tokens):
  ids=[]
  for a,b in [r['spans'][:2],r['spans'][2:]]:
   found=[i for i,(_,x,y) in enumerate(t) if x==a and y==b+1];assert len(found)==1;ids.append(found[0])
  vals.append(ids)
 gold=torch.tensor([r['operator'] for r in rows]);args=torch.tensor(vals);mask=torch.ones_like(args,dtype=torch.bool);mask[(gold==0)|(gold==6),1]=False
 return gold,args,mask
def evaluate(model):
 values=[]
 with torch.no_grad():
  for begin in range(0,len(held),64):
   batch=held[begin:begin+64];o,p,t=model([r['text'] for r in batch]);g,a,m=targets(batch,t)
   values.extend(((o.argmax(-1)==g)&(((p.argmax(-1)==a)|~m).all(-1))).tolist())
 return values
baseline=evaluate(teacher);report=dict(scope='TRAIN held names/combos only; no final test or activation',source_sha=sha,source_exact=sum(baseline),held_n=len(held),arms={})
for arm in ['control','long_context']:
 model=TSISystem(source).language
 for p in model.parameters():p.requires_grad_(False)
 for p in model.context.parameters():p.requires_grad_(True)
 frozen={k:v.clone() for k,v in model.state_dict().items() if not k.startswith('context.')}
 opt=torch.optim.AdamW(model.context.parameters(),lr=1e-5)
 torch.set_rng_state(initial_rng);random.setstate(initial_python)
 dest=STORE/arm;dest.mkdir()
 for step,batches in enumerate(schedule,1):
  batch=batches[arm]
  model.train();opt.zero_grad();o,p,t=model([r['text'] for r in batch]);h=model.context_states['sequence'];g,a,m=targets(batch,t)
  loss=F.cross_entropy(o,g)+F.cross_entropy(p.reshape(-1,p.shape[-1])[m.reshape(-1)],a.reshape(-1)[m.reshape(-1)])
  with torch.no_grad():to,tp,tt=teacher([r['text'] for r in batch]);correct=(to.argmax(-1)==g)&(((tp.argmax(-1)==a)|~m).all(-1))
  if correct.any():
   loss+=.2*F.kl_div(F.log_softmax(o[correct],-1),F.softmax(to[correct],-1),reduction='batchmean')
   chosen=(m&correct[:,None]).reshape(-1);loss+=.2*F.kl_div(F.log_softmax(p.reshape(-1,p.shape[-1])[chosen],-1),F.softmax(tp.reshape(-1,tp.shape[-1])[chosen],-1),reduction='batchmean')
  aux=[]
  if arm=='state_consistency':
   for j,r in enumerate(batch):
    if r in train and r['group']!='plain':
     body=plain[r['pair_id']]['text'];begin=r['text'].index(body);end=begin+len(body);ids=[i for i,(_,x,y) in enumerate(t[j]) if x>=begin and y<=end]
     now=h[j,ids];ref=references[r['pair_id']];assert now.shape==ref.shape;aux.append(F.mse_loss(now,ref))
   if aux:loss+=torch.stack(aux).mean()
  assert torch.isfinite(loss);loss.backward();assert all(p.grad is None or torch.isfinite(p.grad).all() for p in model.parameters());torch.nn.utils.clip_grad_norm_(model.context.parameters(),1);opt.step()
  assert all(torch.isfinite(p).all() for p in model.parameters());assert all(torch.equal(model.state_dict()[k],v) for k,v in frozen.items())
  cp=dict(model_kind='word_lexical_attention',weights=model.trainable_state(),optimizer=opt.state_dict(),rng=random.getstate(),torch_rng=torch.get_rng_state(),step=step,next_index=step,source=str(source),source_sha=sha,base_sha=teacher.base_sha if hasattr(teacher,'base_sha') else torch.load(source,weights_only=True)['base_sha'],last_batch=batch,schedule_file=str(STORE/'schedule.pt'),trainable='context_only',optimizer_initialization='fresh AdamW BOTH one context group; source optimizer archived',lexical_frozen=True,context_frozen=False,all_noncontext_bitwise_unchanged=True,loss=float(loss.detach()),state_consistency_weight=0,data_arm=arm)
  path=dest/f'step_{step}.pt';tmp=path.with_suffix('.tmp');torch.save(cp,tmp);tmp.replace(path)
  if step%10==0:print(arm,step,float(loss.detach()),flush=True)
 now=evaluate(model);report['arms'][arm]=dict(exact=sum(now),lost=sum(b and not c for b,c in zip(baseline,now)),gained=sum(not b and c for b,c in zip(baseline,now)),correct=now)
 assert hashlib.sha256(source.read_bytes()).hexdigest()==sha
 (ROOT.parents[1]/'outputs/TSI_KONTEKST_NATURALNA_EKSPOZYCJA_POROWNANIE.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:{x:v[x] for x in ['exact','lost','gained']} for k,v in report['arms'].items()}),flush=True)
