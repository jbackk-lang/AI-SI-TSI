from pathlib import Path
import torch,json,random,hashlib,os
from system import TSISystem
from word_endpoint_readout import WordEndpointReadout
ROOT=Path(__file__).parent;torch.set_num_threads(1);STORE=ROOT/'artifacts/endpoint_readout_comparison';OUT=ROOT.parents[1]/'outputs/TSI_OPERATOR_ODCZYT_POROWNANIE.json'
if STORE.exists() or OUT.exists():raise RuntimeError('Existing comparison; inspect before duplicate')
STORE.mkdir();random.seed(7351924);torch.manual_seed(7351924)
source=ROOT/'artifacts/best/word_operator_control_50.pt';sha=hashlib.sha256(source.read_bytes()).hexdigest();cp=torch.load(source,weights_only=True);init=torch.load(ROOT/'artifacts/endpoint_readout_transfer/initial.pt',weights_only=True);assert init['source_sha']==sha
cache=torch.load(ROOT/'artifacts/projected_selector_retention_repair/schedule_cache.pt',weights_only=True);original=[r for r,yes in zip(cache['rows'],cache['training_masks']['augmented'].tolist()) if yes]
def names(r):return [r['text'][a:b+1] for a,b in [r['spans'][:2],r['spans'][2:]]][:1 if r['operator'] in [0,6] else 2]
# Reserve entire name set from selected TRAIN pairs; exclude every overlapping row.
heldnames=set(n for r in original[::17][:25] for n in names(r));train=[r for r in original if not set(names(r))&heldnames];held=[r for r in original if set(names(r))<=heldnames]
trainnames=set(n for r in train for n in names(r));assert not trainnames&heldnames
blocked=set()
for p in ROOT.glob('artifacts/*frozen*.json'):
 try:rr=json.loads(p.read_text(encoding='utf-8'))
 except (ValueError,UnicodeError):continue
 if not isinstance(rr,list):continue
 for r in rr:
  if isinstance(r,dict):blocked.update(r.get('arguments',[]));blocked.update(n for n,v in r.get('facts',[]))
train=[r for r in train if not set(names(r))&blocked];assert train
# Extra names from TRAIN only, same saved texts for both arms.
def variants(rows,donors):
 result=[]
 for j,r in enumerate(rows):
  extra=names(donors[(j+31)%len(donors)])[0]
  for mode,suffix in [('original',''),('neutral',' Dopisek: '+('x'*len(extra))+'.'),('name',' Dopisek: '+extra+'.')]:
   text=r['text']+suffix
   if len(text)<=160:result.append(dict(r,text=text,variant=mode))
 return result
new=variants(train,train);heldrows=variants(held,held or train);schedule=[]
for step in range(50):schedule.append([random.randrange(len(new)) for _ in range(32)]+[random.randrange(len(new)) for _ in range(32)])
# Last32 replay are explicitly original training rows, not footer rows.
replay=train;saved_rng=torch.get_rng_state();torch.save(dict(new_rows=new,replay_rows=replay,held_rows=heldrows,batch_ids=schedule,torch_rng=saved_rng,python_rng=random.getstate(),train_names=sorted(trainnames),held_names=sorted(heldnames),source_sha=sha),STORE/'schedule.pt');(STORE/'training_names_seen.json').write_text(json.dumps(sorted(trainnames)),encoding='utf-8')
teacher=TSISystem(source).language;teacher.eval()
def evaluate(model,rows):
 flags=[];opflags=[]
 with torch.no_grad():
  for start in range(0,len(rows),64):
   rr=rows[start:start+64];o,p,t=model([r['text'] for r in rr])
   for j,r in enumerate(rr):
    gold=names(r);actual=[t[j][int(k)][0] for k in p[j].argmax(-1)[:len(gold)]];good=int(o[j].argmax())==r['operator'];opflags.append(good);flags.append(good and actual==gold)
 return dict(n=len(rows),operator=sum(opflags),exact=sum(flags),flags=flags)
# names(r) uses original spans: suffix insertion preserves them.
reports={};evalrows=heldrows[:300];baseline=evaluate(teacher,evalrows)
for arm in ['native_control','endpoint']:
 torch.set_rng_state(saved_rng);random.setstate(torch.load(STORE/'schedule.pt',weights_only=True)['python_rng'])
 model=TSISystem(source).language if arm=='native_control' else WordEndpointReadout(teacher.memory)
 if arm=='endpoint':model.load_trainable_state(init['weights'])
 for n,p in model.named_parameters():p.requires_grad_(n.startswith('operator.') if arm=='native_control' else n.startswith('endpoint_'))
 fixed={n:p.detach().clone() for n,p in model.named_parameters() if not p.requires_grad};opt=torch.optim.AdamW([p for p in model.parameters() if p.requires_grad],lr=.001,weight_decay=0)
 folder=STORE/arm;folder.mkdir();checks=[]
 for step,ids in enumerate(schedule,1):
  batch=[new[k] for k in ids[:32]]+[replay[k%len(replay)] for k in ids[32:]];texts=[r['text'] for r in batch];gold=torch.tensor([r['operator'] for r in batch]);model.zero_grad();o,_,_=model(texts)
  with torch.no_grad():old,_,_=teacher(texts);correct=old.argmax(-1)==gold
  loss=torch.nn.functional.cross_entropy(o,gold)
  if correct.any():loss=loss+.2*torch.nn.functional.kl_div(o[correct].log_softmax(-1),old[correct].softmax(-1),reduction='batchmean')
  assert torch.isfinite(loss);loss.backward();assert all(p.grad is None or torch.isfinite(p.grad).all() for p in model.parameters());opt.step()
  assert all(torch.isfinite(p).all() for p in model.parameters());assert all(torch.equal(p.detach(),fixed[n]) for n,p in model.named_parameters() if n in fixed)
  state=dict(model_kind='word_lexical_attention' if arm=='native_control' else 'word_endpoint_readout',weights=model.trainable_state(),optimizer=opt.state_dict(),torch_rng=torch.get_rng_state(),python_rng=random.getstate(),last_batch=batch,step=step,next_index=step,source_sha=sha,base_path=cp['base_path'],base_sha=cp['base_sha'],schedule_path=str(STORE/'schedule.pt'),optimizer_initialization='fresh AdamW both arms, lr .001, different trainable parameter counts',frozen_weights_bitwise_unchanged=True)
  tmp=folder/f'step_{step}.tmp';torch.save(state,tmp);os.replace(tmp,folder/f'step_{step}.pt')
  if step%10==0:
   metrics=evaluate(model,evalrows);flags=metrics.pop('flags');metrics.update(lost=sum(a and not b for a,b in zip(baseline['flags'],flags)),gained=sum(not a and b for a,b in zip(baseline['flags'],flags)));checks.append(dict(step=step,loss=float(loss.detach()),held=metrics));print(json.dumps(dict(arm=arm,check=checks[-1])),flush=True)
 reports[arm]=dict(trainable_parameters=sum(p.numel() for p in model.parameters() if p.requires_grad),checks=checks)
OUT.write_text(json.dumps(dict(scope='Bounded50 comparison. Same saved batches; fresh optimizers BOTH, native operator903 vs new endpoint66, not pure capacity isolation. Held names excluded all TRAIN rows, same frame families NOT final independent test. No actual TEST names trained. Native opCE +correct-source TRAIN KL. Existing parameters except native_control operator frozen; endpoint freezes every old parameter. Arguments unchanged. No gold boundary at inference. SYSTEM lacks endpoint dispatch: validator must load explicit class.',source_sha=sha,train_rows=len(train),held_rows=len(heldrows),baseline={k:v for k,v in baseline.items() if k!='flags'},arms=reports),indent=2),encoding='utf-8')
