from pathlib import Path
import torch,json,numpy as np,random,hashlib,os
from scipy.optimize import linprog
from scipy import sparse
from system import TSISystem
from word_relational_residual import WordRelationalResidual
from semantic_pointer_training import semantic_pointer_correct
ROOT=Path(__file__).parent;torch.set_num_threads(1);CACHE=ROOT/'artifacts/expanded_protection_cache';STORE=ROOT/'artifacts/expanded_protection_heads';OUT=ROOT.parents[1]/'outputs/TSI_OCHRONA_ROZSZERZONA_POROWNANIE.json'
if STORE.exists() or OUT.exists():raise RuntimeError('Existing controlled run; inspect not duplicate')
cache=torch.load(CACHE/'cache.pt',weights_only=True);initial=torch.load(CACHE/'initial.pt',weights_only=True);source=ROOT/'artifacts/best/word_operator_control_50.pt';assert hashlib.sha256(source.read_bytes()).hexdigest()==cache['source_sha'];assert hashlib.sha256(Path(cache['encoder_path']).read_bytes()).hexdigest()==cache['encoder_sha'];STORE.mkdir();examples=cache['examples'];C=cache['constraint_matrix'].numpy();b=cache['constraint_rhs'].numpy();protected=cache['protected_ids'];lookup={e['row']['text']:i for i,e in enumerate(examples)};teacher=TSISystem(source).language;model=WordRelationalResidual(teacher.memory);model.load_trainable_state(initial['weights']);model.relational_enabled=True
for p in model.parameters():p.requires_grad_(False)
fixed={k:v.clone() for k,v in model.trainable_state().items() if not k.startswith(('relation_operator.','relation_arguments.'))};eye=np.eye(295);normA=sparse.hstack([sparse.csr_matrix(np.vstack([eye,-eye])),-np.ones((590,1))],format='csr');baseA=sparse.hstack([-sparse.csr_matrix(C),sparse.csr_matrix((len(C),1))],format='csr');A=sparse.vstack([baseA,normA],format='csr');objective=np.r_[np.zeros(295),1.]
def cached_logits(vector,e):
 op=e['op']+torch.nn.functional.linear(e['pool'],vector[:224].reshape(7,32),vector[224:231]);ptr=e['pointer']+torch.nn.functional.linear(e['tokenfeatures'],vector[231:].reshape(2,32)).T.masked_fill(e['pointer']<=-1e3,0);return op,ptr

def flags(vector):
 out=[]
 for e in examples:
  o,p=cached_logits(vector,e);gold=e['row']['operator'];idx=p.argmax(-1);out.append(int(o.argmax())==gold and all(e['tokens'][int(idx[k])][0]==name for k,name in enumerate(e['names'])))
 return out

def set_model(vector):
 with torch.no_grad():model.relation_operator.weight.copy_(vector[:224].reshape(7,32).float());model.relation_operator.bias.copy_(vector[224:231].float());model.relation_arguments.weight.copy_(vector[231:].reshape(2,32).float())

def runtime_protected_lost(vector):
 set_model(vector);lost=0
 with torch.no_grad():
  for start in range(0,len(protected),64):
   ids=protected[start:start+64];rr=[examples[i]['row'] for i in ids];o,p,t=model([r['text'] for r in rr]);req=torch.tensor([[True,r['operator'] not in [0,6]] for r in rr]);good=(o.argmax(-1)==torch.tensor([r['operator'] for r in rr]))&semantic_pointer_correct(p,t,rr,req);lost+=int((~good).sum())
 return lost
oldcache=torch.load(ROOT/'artifacts/constrained_relational_head_cache/cache.pt',weights_only=True);extra=[e['row'] for e in examples[1617:]];assert len(extra)==140
# Same fixed 64-row budget in both arms: 48 prior schedule rows plus 16 cyclic new protection rows.
cache['batches']=[batch[:48]+[extra[(16*k+j)%140] for j in range(16)] for k,batch in enumerate(cache['batches'])]
reports={};random.seed(68219374);torch.manual_seed(68219374);initialrng=torch.get_rng_state();pythonrng=random.getstate();torch.save(dict(batches=cache['batches'],protected_ids=protected,cache_path=str(CACHE/'cache.pt'),initial_path=str(CACHE/'initial.pt'),source_sha=cache['source_sha'],torch_rng=initialrng,python_rng=pythonrng),STORE/'schedule.pt')
for arm in ['old_protection','expanded_protection']:
 protected=oldcache['protected_ids'] if arm=='old_protection' else cache['protected_ids'];C=(oldcache if arm=='old_protection' else cache)['constraint_matrix'].numpy();b=(oldcache if arm=='old_protection' else cache)['constraint_rhs'].numpy();baseA=sparse.hstack([-sparse.csr_matrix(C),sparse.csr_matrix((len(C),1))],format='csr');A=sparse.vstack([baseA,normA],format='csr')
 torch.set_rng_state(initialrng);random.setstate(pythonrng);vector=torch.nn.Parameter(torch.zeros(295,dtype=torch.float64));optimizer=torch.optim.SGD([vector],lr=.01,momentum=0,weight_decay=0);folder=STORE/arm;folder.mkdir();checks=[];accepted=0
 for step,batch in enumerate(cache['batches'],1):
  prior=vector.detach().clone();optimizer.zero_grad();losses=[]
  for r in batch:
   e=examples[lookup[r['text']]];o,p=cached_logits(vector,e);losses.append(torch.nn.functional.cross_entropy(o[None,:],torch.tensor([r['operator']])))
   for k,name in enumerate(e['names']):
    good=[i for i,w in enumerate(e['tokens']) if w[0]==name];losses.append(-p[k].log_softmax(-1)[good].logsumexp(0))
  loss=torch.stack(losses).mean();assert torch.isfinite(loss);loss.backward();assert torch.isfinite(vector.grad).all();torch.nn.utils.clip_grad_norm_([vector],1.);optimizer.step();proposed=vector.detach().numpy().copy();solver='not_needed';ok=True;minimum=float((C@proposed-b).min())
  if True and minimum < -1e-8:
   rhs=np.r_[-b,proposed,-proposed];result=linprog(objective,A_ub=A,b_ub=rhs,bounds=[(None,None)]*295+[(0,None)],method='highs',options={'time_limit':15.,'primal_feasibility_tolerance':1e-8,'dual_feasibility_tolerance':1e-8});solver=str(result.status)
   if result.success:
    with torch.no_grad():vector.copy_(torch.tensor(result.x[:295]))
   else:ok=False
  minimum=float((C@vector.detach().numpy()-b).min());runtime_lost=runtime_protected_lost(vector.detach())
  if True and (not ok or minimum < -1e-7 or runtime_lost):
   with torch.no_grad():vector.copy_(prior)
   ok=False;runtime_lost=runtime_protected_lost(vector.detach());minimum=float((C@vector.detach().numpy()-b).min());assert runtime_lost==0 and minimum>=-1e-7
  if True:assert runtime_lost==0 and minimum>=-1e-7
  accepted+=ok;assert torch.isfinite(vector).all();set_model(vector.detach());assert all(torch.equal(v,fixed[k]) for k,v in model.trainable_state().items() if k in fixed)
  entry=dict(step=step,loss=float(loss.detach()),accepted=bool(ok),solver_status=solver,minimum_constraint_slack=minimum,native_float32_protected_lost=runtime_lost)
  if step%10==0 or step==1:
   with torch.no_grad():f=flags(vector.detach());entry.update(training_correct=sum(f),training_lost=sum(e['correct'] and not flag for e,flag in zip(examples,f)),training_gained=sum(not e['correct'] and flag for e,flag in zip(examples,f)))
   print(json.dumps(dict(arm=arm,check=entry)),flush=True)
  checks.append(entry);state=dict(model_kind='word_relational_residual',relational_enabled=True,weights=model.trainable_state(),head_vector=vector.detach().clone(),optimizer=optimizer.state_dict(),torch_rng=torch.get_rng_state(),python_rng=random.getstate(),last_batch=batch,step=step,next_index=step,base_path=initial['base_path'],base_sha=initial['base_sha'],source_sha=cache['source_sha'],encoder_sha=cache['encoder_sha'],cache_path=str(CACHE/'cache.pt'),schedule_path=str(STORE/'schedule.pt'),optimizer_initialization='fresh SGD single FLATTENED295 float64 vector bothlr.01/no momentum/no decay; encoderALLfrozen, sourceexactzeroheads',acceptance=entry)
  tmp=folder/f'step_{step}.tmp';torch.save(state,tmp);os.replace(tmp,folder/f'step_{step}.pt')
 reports[arm]=dict(accepted_steps=accepted,protected_examples=len(protected),protected_inequalities=len(C),checks=checks);OUT.write_text(json.dumps(dict(scope='Controlled 50 head-only SGD, same frozen encoder, zero heads and identical 64-row batches: 48 old plus 16 cyclic new TRAIN rows. Only protection coverage differs: old899 versus augmented1039. Projected closest L-infinity proposal in exact linear protected TRAINpolytope, not averagegradient constraint. Protect fixedsourcewinninggoodtoken against wrongnames, conservative alias policy; unusedheadignored. Everyupdatefloat64fullinequality and nativefloat32NNargmaxverify, rollbackfailedpoints; alloldweightsfrozen. LPONLYtrainingoptimizer, no inference solver/rules. Constraints protect fixed TRAIN examples not unseen generalization; no activation. Resume single flattened295vectoroptimizer, NOT modelparamgroup optimizer. Bothstates archived.',source_sha=cache['source_sha'],encoder_sha=cache['encoder_sha'],protected_examples=len(protected),protected_inequalities=len(C),arms=reports),indent=2),encoding='utf-8')
for step in range(1,51):assert torch.load(STORE/'old_protection'/f'step_{step}.pt',weights_only=True)['last_batch']==torch.load(STORE/'expanded_protection'/f'step_{step}.pt',weights_only=True)['last_batch']
assert hashlib.sha256(source.read_bytes()).hexdigest()==cache['source_sha'];print('All50 matched batches/sourceSHA verified',flush=True)
