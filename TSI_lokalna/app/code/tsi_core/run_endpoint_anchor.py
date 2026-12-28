from pathlib import Path
import torch,json,random,hashlib,os,ast
from system import TSISystem
from word_endpoint_readout import WordEndpointReadout
from word_language import tokenize
ROOT=Path(__file__).parent;torch.set_num_threads(1);OLD=ROOT/'artifacts/endpoint_readout_comparison';STORE=ROOT/'artifacts/endpoint_anchor_comparison';OUT=ROOT.parents[1]/'outputs/TSI_OPERATOR_ODCZYT_KOTWICA_POROWNANIE.json'
if STORE.exists() or OUT.exists():raise RuntimeError('Existing trial; inspect, do not duplicate')
source=ROOT/'artifacts/best/word_operator_control_50.pt';sha=hashlib.sha256(source.read_bytes()).hexdigest();cp=torch.load(source,weights_only=True);init=torch.load(ROOT/'artifacts/endpoint_readout_transfer/initial.pt',weights_only=True);schedule=torch.load(OLD/'schedule.pt',weights_only=True);assert init['source_sha']==sha==schedule['source_sha']
STORE.mkdir();random.setstate(schedule['python_rng']);torch.set_rng_state(schedule['torch_rng']);teacher=TSISystem(source).language;teacher.eval();model=WordEndpointReadout(teacher.memory);model.load_trainable_state(init['weights'])
for n,p in model.named_parameters():p.requires_grad_(n.startswith('endpoint_'))
fixed={n:p.detach().clone() for n,p in model.named_parameters() if not p.requires_grad};opt=torch.optim.AdamW([p for p in model.parameters() if p.requires_grad],lr=.001,weight_decay=0)
# Reuse completed matched no-supervision control, no repeat training.
batches=[torch.load(OLD/'endpoint'/f'step_{i}.pt',weights_only=True)['last_batch'] for i in range(1,51)]
def names(r):return [r['text'][a:b+1] for a,b in [r['spans'][:2],r['spans'][2:]]][:1 if r['operator'] in [0,6] else 2]
def evaluate(model,rows):
 flags=[];ops=[];rank1=0;endn=0
 with torch.no_grad():
  for start in range(0,len(rows),64):
   batch=rows[start:start+64];o,p,t=model([r['text'] for r in batch]);w=model.context_states.get('endpoint_weights')
   for j,r in enumerate(batch):
    good=int(o[j].argmax())==r['operator'];expected=names(r);actual=[t[j][int(k)][0] for k in p[j].argmax(-1)[:len(expected)]];ops.append(good);flags.append(good and actual==expected)
    if w is not None and r.get('variant') in ['neutral','name']:
     spans=[r['spans'][:2],r['spans'][2:]][:1 if r['operator'] in [0,6] else 2];last=max(b for a,b in spans);target=next(k for k,token in enumerate(t[j]) if token[1]<=last<token[2]);rank1+=int(w[j].argmax())==target;endn+=1
 return dict(n=len(rows),operator=sum(ops),exact=sum(flags),flags=flags,endpoint_rank1=rank1,endpoint_n=endn)
# Balanced variant monitor, all400 base rows held from current adaptation.
evalrows=schedule['held_rows'];baseline=evaluate(teacher,evalrows);checks=[]
for step,batch in enumerate(batches,1):
 texts=[r['text'] for r in batch];gold=torch.tensor([r['operator'] for r in batch]);model.zero_grad();o,_,tokens=model(texts)
 with torch.no_grad():old,_,_=teacher(texts);correct=old.argmax(-1)==gold
 op_loss=torch.nn.functional.cross_entropy(o,gold)
 if correct.any():op_loss=op_loss+.2*torch.nn.functional.kl_div(o[correct].log_softmax(-1),old[correct].softmax(-1),reduction='batchmean')
 ids=[];targets=[]
 for j,r in enumerate(batch):
  if r.get('variant') in ['neutral','name']:
   spans=[r['spans'][:2],r['spans'][2:]][:1 if r['operator'] in [0,6] else 2];last=max(b for a,b in spans);ids.append(j);targets.append(next(k for k,t in enumerate(tokens[j]) if t[1]<=last<t[2]))
 h=model.context_states['sequence'];scores=model.endpoint_score(h[:,:,:64]).squeeze(-1);valid=torch.arange(h.shape[1])[None,:]<torch.tensor([len(t) for t in tokens])[:,None];scores=scores.masked_fill(~valid,-1e4);end_loss=torch.nn.functional.cross_entropy(scores[ids],torch.tensor(targets)) if ids else scores.sum()*0
 loss=op_loss+end_loss;assert torch.isfinite(loss);loss.backward();assert all(p.grad is None or torch.isfinite(p.grad).all() for p in model.parameters());opt.step();assert all(torch.isfinite(p).all() for p in model.parameters());assert all(torch.equal(p.detach(),fixed[n]) for n,p in model.named_parameters() if n in fixed)
 state=dict(model_kind='word_endpoint_readout',weights=model.trainable_state(),optimizer=opt.state_dict(),torch_rng=torch.get_rng_state(),python_rng=random.getstate(),last_batch=batch,step=step,next_index=step,source_sha=sha,base_path=cp['base_path'],base_sha=cp['base_sha'],initial_path=str(ROOT/'artifacts/endpoint_readout_transfer/initial.pt'),matched_control_path=str(OLD/'endpoint'/f'step_{step}.pt'),optimizer_initialization='fresh AdamW lr .001/no decay, same initial and batches as archived control',frozen_weights_bitwise_unchanged=True,endpoint_supervision_weight=1.,endpoint_target='rightmost required TRAIN argument token, not utterance end')
 tmp=STORE/f'step_{step}.tmp';torch.save(state,tmp);os.replace(tmp,STORE/f'step_{step}.pt');assert batch==torch.load(OLD/'endpoint'/f'step_{step}.pt',weights_only=True)['last_batch']
 if step%10==0:
  metrics=evaluate(model,evalrows);flags=metrics.pop('flags');metrics.update(lost=sum(a and not b for a,b in zip(baseline['flags'],flags)),gained=sum(not a and b for a,b in zip(baseline['flags'],flags)));checks.append(dict(step=step,op_loss=float(op_loss.detach()),endpoint_loss=float(end_loss.detach()),held=metrics));print(json.dumps(checks[-1]),flush=True)
report=dict(scope='Bounded direct TRAIN endpoint-supervision comparison, old completed no-supervision endpoint50 reused as exactly matched control to avoid duplicate training. Same initialweights/source/batches/freshoptimizer hyperparameters, all oldweights frozen. Target rightmost required argument anchor from TRAIN spans only; not semantic endpoint; no boundary at inference. Held names reserved this adaptation ONLY, historically source-seen possible. Rank accuracy alone not success. Arguments unchanged. Explicit class required; SYSTEM lacks newkind. No activation.',source_sha=sha,trainable_parameters=66,all50batches_identical=True,control_path=str(OLD/'endpoint/step_50.pt'),checks=checks,baseline={k:v for k,v in baseline.items() if k!='flags'})
OUT.write_text(json.dumps(report,indent=2),encoding='utf-8')
