from pathlib import Path
import torch,json,numpy as np,hashlib
from scipy.optimize import linprog
from scipy import sparse
from system import TSISystem
from word_relational_residual import WordRelationalResidual
from semantic_pointer_training import semantic_pointer_correct
ROOT=Path(__file__).parent;torch.set_num_threads(1);OUT=ROOT.parents[1]/'outputs/TSI_OCHRONA_ROZSZERZONA_WYKONALNOSC.json';STORE=ROOT/'artifacts/expanded_protection_cache'
if OUT.exists() or STORE.exists():raise RuntimeError('Existing feasibility diagnostic')
STORE.mkdir();source=ROOT/'artifacts/best/word_operator_control_50.pt';sha=hashlib.sha256(source.read_bytes()).hexdigest();teacher=TSISystem(source).language;cp=torch.load(ROOT/'artifacts/relational_comparison/relational/step_50.pt',weights_only=True);model=WordRelationalResidual(teacher.memory);model.load_trainable_state(cp['weights']);model.relational_enabled=True;model.eval();schedule=torch.load(ROOT/'artifacts/relational_comparison/schedule.pt',weights_only=True);unique={}
for batch in schedule['batches']:
 for r in batch:unique.setdefault(r['text'],r)
old_rows=list(unique.values());extra=torch.load(ROOT/'artifacts/fragile_training_protection/rows.pt',weights_only=True)['rows'];assert len(extra)==140;assert not set(r['text'] for r in old_rows)&set(r['text'] for r in extra);rows=old_rows+extra;examples=[]
with torch.no_grad():
 for start in range(0,len(rows),64):
  rr=rows[start:start+64];texts=[r['text'] for r in rr];o,p,t=teacher(texts);model(texts);z=model.context_states['relation_sequence'];valid=torch.arange(z.shape[1])[None,:]<torch.tensor([len(x) for x in t])[:,None];pool=model.relation_pool(z).squeeze(-1).masked_fill(~valid,-1e4).softmax(-1);features=(pool[:,:,None]*z).sum(1)
  for j,r in enumerate(rr):
   names=[r['text'][a:b+1] for a,b in [r['spans'][:2],r['spans'][2:]]][:1 if r['operator'] in [0,6] else 2];chosen=p[j].argmax(-1);correct=int(o[j].argmax())==r['operator'] and all(t[j][int(chosen[k])][0]==name for k,name in enumerate(names));examples.append(dict(row=r,tokens=t[j],op=o[j].double().numpy(),pointer=p[j,:,:len(t[j])].double().numpy(),tokenfeatures=z[j,:len(t[j])].double().numpy(),pool=features[j].double().numpy(),names=names,correct=correct))
def constraints(e,protect):
 matrix=[];rhs=[];gold=e['row']['operator'];phi=e['pool'];o=e['op'];desired=0.0 if protect else 1e-4
 for wrong in range(7):
  if wrong==gold:continue
  c=np.zeros(295);c[gold*32:(gold+1)*32]=phi;c[wrong*32:(wrong+1)*32]-=phi;c[224+gold]=1;c[224+wrong]=-1;matrix.append(c);rhs.append(desired-(o[gold]-o[wrong]))
 for slot,name in enumerate(e['names']):
  good=[i for i,w in enumerate(e['tokens']) if w[0]==name];winner=max(good,key=lambda k:e['pointer'][slot,k]);z=e['tokenfeatures']
  for wrong,w in enumerate(e['tokens']):
   if wrong in good or e['pointer'][slot,wrong]<=-1e3:continue
   c=np.zeros(295);c[231+32*slot:231+32*(slot+1)]=z[winner]-z[wrong];matrix.append(c);rhs.append(desired-(e['pointer'][slot,winner]-e['pointer'][slot,wrong]))
 return np.array(matrix),np.array(rhs)
protected=[i for i,e in enumerate(examples) if e['correct']];parts=[constraints(examples[i],True) for i in protected];C=np.vstack([x[0] for x in parts]);b=np.concatenate([x[1] for x in parts]);assert np.min(-b)>=-1e-7
# Prepare TRAIN-only cache for exact-affine output-head updates.
cache_examples=[]
for e in examples:
 cache_examples.append({k:torch.tensor(v) if isinstance(v,np.ndarray) else v for k,v in e.items()})
torch.save(dict(examples=cache_examples,protected_ids=protected,constraint_matrix=torch.tensor(C),constraint_rhs=torch.tensor(b),source_sha=sha,encoder_path=str(ROOT/'artifacts/relational_comparison/relational/step_50.pt'),encoder_sha=hashlib.sha256((ROOT/'artifacts/relational_comparison/relational/step_50.pt').read_bytes()).hexdigest(),batches=schedule['batches'],scope='TRAIN-only frozen neural feature cache, no inference lookup'),STORE/'cache.pt')
with torch.no_grad():model.relation_operator.weight.zero_();model.relation_operator.bias.zero_();model.relation_arguments.weight.zero_()
# Verify exact initial SOURCE function after replacing heads by zero.
with torch.no_grad():
 for start in range(0,len(rows),32):
  rr=rows[start:start+32];texts=[r['text'] for r in rr];a,p,t=teacher(texts);o,q,u=model(texts);assert torch.equal(a,o) and torch.equal(p,q)
torch.save(dict(model_kind='word_relational_residual',relational_enabled=True,weights=model.trainable_state(),base_path=cp['base_path'],base_sha=cp['base_sha'],source_sha=sha,encoder_source=str(ROOT/'artifacts/relational_comparison/relational/step_50.pt'),torch_rng=torch.get_rng_state(),optimizer_initialization='None, frozen learned encoder plus zero295new heads, SOURCE exact'),STORE/'initial.pt')
prior=json.loads((ROOT.parents[1]/'outputs/TSI_RELACJE_WYKONALNOSC_TRENING.json').read_text(encoding='utf-8'));targets=[r['training_index'] for r in prior['results']];targetparts=[constraints(examples[i],False) for i in targets];fullC=np.vstack([C]+[v[0] for v in targetparts]);fullb=np.concatenate([b]+[v[1] for v in targetparts]);eye=np.eye(295);norm=sparse.hstack([sparse.csr_matrix(np.vstack([eye,-eye])),-np.ones((590,1))],format='csr');A=sparse.hstack([-sparse.csr_matrix(fullC),sparse.csr_matrix((len(fullC),1))],format='csr');A=sparse.vstack([A,norm],format='csr');result=linprog(np.r_[np.zeros(295),1.],A_ub=A,b_ub=np.r_[-fullb,np.zeros(590)],bounds=[(None,None)]*295+[(0,None)],method='highs',options={'time_limit':30.,'primal_feasibility_tolerance':1e-8,'dual_feasibility_tolerance':1e-8})
report=dict(scope='Joint four TRAIN-target feasibility, expanded protection including 140 prospectively mined TRAIN rows; no TEST constraints. TRAINfeaturecache and SOURCE-exact zerohead initializer prepared; no SGDtraining or activation. Source checkpoints unchanged. Not generalizationproof.',status=int(result.status),message=result.message,n=len(examples),protected=len(protected),constraints=len(C),targets=targets,initial_source_exact=True,old_rows=len(old_rows),added_rows=len(extra),new_protected=sum(e['correct'] for e in examples[len(old_rows):]));assert report['new_protected']==140;assert len(protected)==1039
if result.success:
 w=result.x[:295];report.update(linf_norm=float(abs(w).max()),l2_norm=float(np.linalg.norm(w)),minimum_slack=float((fullC@w-fullb).min()));assert np.isfinite(w).all();assert report['minimum_slack']>=-1e-7
 with torch.no_grad():model.relation_operator.weight.copy_(torch.tensor(w[:224].reshape(7,32),dtype=torch.float32));model.relation_operator.bias.copy_(torch.tensor(w[224:231],dtype=torch.float32));model.relation_arguments.weight.copy_(torch.tensor(w[231:].reshape(2,32),dtype=torch.float32))
 flags=[]
 with torch.no_grad():
  for start in range(0,len(rows),64):
   rr=rows[start:start+64];o,p,t=model([r['text'] for r in rr]);req=torch.tensor([[True,r['operator'] not in [0,6]] for r in rr]);f=(o.argmax(-1)==torch.tensor([r['operator'] for r in rr]))&semantic_pointer_correct(p,t,rr,req);flags.extend(f.tolist())
 report.update(runtime_float32_protected_lost=sum(not flags[k] for k in protected),targets_correct=sum(flags[i] for i in targets),total_gained=sum(not e['correct'] and flags[i] for i,e in enumerate(examples)))
 torch.save(dict(diagnostic_head_vector=torch.tensor(w),source_sha=sha,scope='Joint LP proposal DIAGNOSTIC ONLY not inference checkpoint'),STORE/'joint_proposal.pt')
candidate=torch.load(ROOT/'artifacts/constrained_relational_heads/projected/step_50.pt',weights_only=True);model.load_trainable_state(candidate['weights']);flags=[]
with torch.no_grad():
 for start in range(0,len(rows),64):
  rr=rows[start:start+64];o,p,t=model([r['text'] for r in rr]);req=torch.tensor([[True,r['operator'] not in [0,6]] for r in rr]);flags.extend(((o.argmax(-1)==torch.tensor([r['operator'] for r in rr]))&semantic_pointer_correct(p,t,rr,req)).tolist())
report['prior_candidate_protected_lost']=sum(not flags[k] for k in protected);report['prior_candidate_added_lost']=sum(not flags[k] for k in range(len(old_rows),len(rows)));report['prior_candidate_minimum_expanded_slack']=float((torch.tensor(C)@candidate['head_vector'].double()-torch.tensor(b)).min())
assert hashlib.sha256(source.read_bytes()).hexdigest()==sha;OUT.write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
