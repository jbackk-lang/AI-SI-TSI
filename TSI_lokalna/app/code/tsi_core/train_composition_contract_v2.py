from pathlib import Path
import torch,random,json,copy,os,hashlib
from system import TSISystem
from semantic_pointer_training import semantic_pointer_loss
ROOT=Path(__file__).parent;STORE=ROOT/'artifacts/composition_contract_v2_training';OUT=ROOT.parents[1]/'outputs/TSI_KOMPOZYCJA_KONTRAKT_V2_NAUKA.json'
if STORE.exists() or OUT.exists():raise RuntimeError('Existing experiment inspect before duplicate')
audit=json.loads((ROOT.parents[1]/'outputs/TSI_KOMPOZYCJA_KONTRAKT_V2_NAZWY.json').read_text(encoding='utf-8'));assert audit['ready_for_single_replication'];assert hashlib.sha256((ROOT/'artifacts/composition_contract_v2_corrected/partitions.json').read_bytes()).hexdigest()==audit['final_partition_sha'];STORE.mkdir();torch.set_num_threads(1)
parent=ROOT/'artifacts/large_argument_historical_replay/step_150.pt';cp=torch.load(parent,weights_only=True);source=ROOT/'artifacts/best/word_operator_control_50.pt';sha=hashlib.sha256(source.read_bytes()).hexdigest();assert cp['source_sha']==sha
old=TSISystem(source).language;initial=TSISystem(parent).language
# Preserve learned enlarged encoder, zero BOTH residual outputs for exact source initial. One predeclared joint training run.
with torch.no_grad():initial.expansion_arguments.weight.zero_();initial.expansion_arguments.bias.zero_();initial.expansion_operator.weight.zero_();initial.expansion_operator.bias.zero_()
initial_weights={k:v.clone() for k,v in initial.trainable_state().items()};random.setstate(cp['python_rng']);torch.set_rng_state(cp['torch_rng'])
schedule=torch.load(ROOT/'artifacts/large_argument_historical_replay/schedule.pt',weights_only=True)['batches'];unique={r['text']:r for batch in schedule for r in batch};rows=list(unique.values());random.shuffle(rows);bank=rows[:896];newrows=torch.load(ROOT/'artifacts/composition_contract_v2_corrected/training_rows.pt',weights_only=True)['rows'];batches=[random.sample(rows,32)+random.sample(newrows,32) for _ in range(50)];rng=random.getstate();trng=torch.get_rng_state()
def names(row):return [row['text'][a:b+1] for a,b in [row['spans'][:2],row['spans'][2:]]]
protected=[];protected_op=[]
with torch.no_grad():
 for start in range(0,len(bank),64):
  chunk=bank[start:start+64];o,p,t=old([r['text'] for r in chunk]);io,ip,it=initial([r['text'] for r in chunk]);assert torch.equal(o,io) and torch.equal(p,ip)
  protected_op.extend(o[j].argmax().item()==r['operator'] for j,r in enumerate(chunk))
  for j,r in enumerate(chunk):protected.append([t[j][int(p[j,k].argmax())][0]==names(r)[k] and (k==0 or r['operator'] not in [0,6]) for k in range(2)])
torch.save(dict(bank=bank,protected_slots=protected,protected_operators=protected_op,batches=batches,python_rng=rng,torch_rng=trng,source_sha=sha),STORE/'schedule.pt')
(STORE/'training_names_seen.json').write_text(json.dumps(sorted({n for r in rows+newrows for n in names(r)})),encoding='utf-8')
def bank_losses(m):
 lost=0
 with torch.no_grad():
  for start in range(0,len(bank),64):
   chunk=bank[start:start+64];o,p,t=m([r['text'] for r in chunk]);oo,_,_=old([r['text'] for r in chunk])
   lost+=sum(bool(protected_op[start+j] and o[j].argmax().item()!=r['operator']) for j,r in enumerate(chunk))
   for j,r in enumerate(chunk):
    for k in range(2):lost+=bool(protected[start+j][k] and t[j][int(p[j,k].argmax())][0]!=names(r)[k])
 return lost
report=dict(scope='ONE preregistered50 jointOP/ARG proposals; explicit freshoptimizer after output reset, learned encoder preserved. Training-only per-slot transaction guard, not global/OOD guarantee. No test gold, no retries.',source_sha=sha,bank_rows=len(bank),protected_slots=sum(sum(x) for x in protected),arms={})
for arm in ['protected']:
 m=TSISystem(parent).language;m.load_trainable_state(initial_weights)
 for n,v in m.named_parameters():v.requires_grad_(n.startswith('expansion_'))
 fixed={n:v.detach().clone() for n,v in m.named_parameters() if not v.requires_grad};opt=torch.optim.AdamW([v for v in m.parameters() if v.requires_grad],lr=.0005,weight_decay=0);random.setstate(rng);torch.set_rng_state(trng);store=STORE/arm;store.mkdir();checks=[];assert bank_losses(m)==0
 for step,batch in enumerate(batches,1):
  before=copy.deepcopy(m.trainable_state());beforeopt=copy.deepcopy(opt.state_dict());beforepy=random.getstate();beforetorch=torch.get_rng_state();opt.zero_grad();o,p,t=m([r['text'] for r in batch]);mask=torch.tensor([[True,r['operator'] not in [0,6]] for r in batch]);loss=torch.nn.functional.cross_entropy(o,torch.tensor([r['operator'] for r in batch]))+semantic_pointer_loss(p,t,batch,mask);assert torch.isfinite(loss);loss.backward();assert all(v.grad is None or torch.isfinite(v.grad).all() for v in m.parameters());torch.nn.utils.clip_grad_norm_([v for v in m.parameters() if v.requires_grad],1);opt.step();assert all(torch.isfinite(v).all() for v in m.parameters());lost=bank_losses(m);accepted=arm=='control' or lost==0
  if not accepted:m.load_trainable_state(before);opt.load_state_dict(beforeopt);random.setstate(beforepy);torch.set_rng_state(beforetorch)
  assert all(torch.equal(v,fixed[n]) for n,v in m.named_parameters() if n in fixed)
  entry=dict(step=step,loss=float(loss.detach()),proposed_bank_losses=lost,accepted=accepted,bank_losses_after=lost if accepted else 0);checks.append(entry)
  state=dict(cp,weights=m.trainable_state(),optimizer=opt.state_dict(),python_rng=random.getstate(),torch_rng=torch.get_rng_state(),step=step,next_index=step,last_batch=batch,schedule_path=str(STORE/'schedule.pt'),trainable_names=[n for n,v in m.named_parameters() if v.requires_grad],optimizer_param_names=[n for n,v in m.named_parameters() if v.requires_grad],actual_trainable_names=[n for n,v in m.named_parameters() if v.requires_grad],optimizer_initialization='Fresh AdamW BOTH arms after zero argument output; saved parent optimizer remains archived',transaction_guard=arm=='protected',acceptance=entry);tmp=store/f'step_{step}.tmp';torch.save(state,tmp);os.replace(tmp,store/f'step_{step}.pt');print(json.dumps(dict(arm=arm,**entry)),flush=True)
 report['arms'][arm]=checks;OUT.write_text(json.dumps(report,indent=2),encoding='utf-8')
assert hashlib.sha256(source.read_bytes()).hexdigest()==sha
