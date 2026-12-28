from pathlib import Path
import torch,json,numpy as np,hashlib
from scipy.optimize import linprog
from scipy import sparse
from system import TSISystem
from word_relational_residual import WordRelationalResidual
from semantic_pointer_training import semantic_pointer_correct
ROOT=Path(__file__).parent;torch.set_num_threads(1);OUT=ROOT.parents[1]/'outputs/TSI_RELACJE_WYKONALNOSC_TRENING.json';STORE=ROOT/'artifacts/relational_feasibility_diagnostic'
if OUT.exists() or STORE.exists():raise RuntimeError('Existing feasibility diagnostic')
STORE.mkdir();source=ROOT/'artifacts/best/word_operator_control_50.pt';sha=hashlib.sha256(source.read_bytes()).hexdigest();teacher=TSISystem(source).language;cp=torch.load(ROOT/'artifacts/relational_comparison/relational/step_50.pt',weights_only=True);model=WordRelationalResidual(teacher.memory);model.load_trainable_state(cp['weights']);model.relational_enabled=True;model.eval();schedule=torch.load(ROOT/'artifacts/relational_comparison/schedule.pt',weights_only=True);unique={}
for batch in schedule['batches']:
 for r in batch:unique.setdefault(r['text'],r)
rows=list(unique.values());examples=[]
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
# Four near-margin source-wrong TRAIN cases from distinct operator classes, not TEST.
wrong=[i for i,e in enumerate(examples) if not e['correct'] and 'position' in e['row']];ranked=sorted(wrong,key=lambda i:max(0,float(constraints(examples[i],False)[1].max())));targets=[];seen=set()
for i in ranked:
 op=examples[i]['row']['operator']
 if op not in seen:targets.append(i);seen.add(op)
 if len(targets)==4:break
results=[];solutions=[];ident=np.eye(295);normrows=sparse.csr_matrix(np.vstack([ident,-ident]));normrows=sparse.hstack([normrows,-np.ones((590,1))],format='csr')
for i in targets:
 targetC,targetb=constraints(examples[i],False);fullC=np.vstack([C,targetC]);fullb=np.concatenate([b,targetb]);A=sparse.hstack([-sparse.csr_matrix(fullC),sparse.csr_matrix((len(fullC),1))],format='csr');A=sparse.vstack([A,normrows],format='csr');bb=np.concatenate([-fullb,np.zeros(590)]);objective=np.r_[np.zeros(295),1.0]
 result=linprog(objective,A_ub=A,b_ub=bb,bounds=[(None,None)]*295+[(0,None)],method='highs',options={'time_limit':15.,'primal_feasibility_tolerance':1e-8,'dual_feasibility_tolerance':1e-8});entry=dict(training_index=i,operator=examples[i]['row']['operator'],status=int(result.status),message=result.message)
 if result.success:
  w=result.x[:295];minimum=float((fullC@w-fullb).min());assert np.isfinite(w).all();entry.update(minimum_full_constraint_slack=minimum,linf_head_norm=float(abs(w).max()),l2_head_norm=float(np.linalg.norm(w)),float64_all_constraints_verified=minimum>=-1e-7)
  # Native float32 NN verification with candidate heads in scratch model; source files untouched.
  with torch.no_grad():model.relation_operator.weight.copy_(torch.tensor(w[:224].reshape(7,32),dtype=torch.float32));model.relation_operator.bias.copy_(torch.tensor(w[224:231],dtype=torch.float32));model.relation_arguments.weight.copy_(torch.tensor(w[231:].reshape(2,32),dtype=torch.float32))
  flags=[]
  with torch.no_grad():
   for start in range(0,len(rows),64):
    rr=rows[start:start+64];o,p,t=model([r['text'] for r in rr]);req=torch.tensor([[True,r['operator'] not in [0,6]] for r in rr]);f=(o.argmax(-1)==torch.tensor([r['operator'] for r in rr]))&semantic_pointer_correct(p,t,rr,req);flags.extend(f.tolist())
  entry.update(runtime_float32_protected_lost=sum(not flags[k] for k in protected),runtime_target_correct=flags[i],runtime_total_gained=sum(not e['correct'] and flags[k] for k,e in enumerate(examples)))
  solutions.append(dict(training_index=i,diagnostic_head_vector=torch.tensor(w),solver='scipy linprog highs',source_sha=sha,encoder_checkpoint=str(ROOT/'artifacts/relational_comparison/relational/step_50.pt')))
 results.append(entry);print(json.dumps(entry),flush=True)
assert hashlib.sha256(source.read_bytes()).hexdigest()==sha;torch.save(dict(scope='Diagnostic LP TRAIN proposals only, NOT inference/deployment checkpoints or optimizer resume',solutions=solutions),STORE/'proposals.pt')
OUT.write_text(json.dumps(dict(scope='TRAIN-only bounded feasibility of frozen learned RELATIONALfeatures, 295affineoutputheadparams. Minimize L-infinityhead norm while protecting ALL899sourcecorrect TRAINexamples and fixing oneTRAINwrong case each. Fixed correct-name winning token protected against wrong-name tokens: sufficient MOREconservative than semantic max-over-alias constraint. No unusedarghead constraints. Float64fullmatrix then nativefloat32scratch verification. Source/all archived checkpoints unchanged. LP results are diagnostic parameterproposals, not learned-performance/modelready claims; solver failures/timeouts do not prove universal infeasibility. No actualTESTnames/labels used.',source_sha=sha,n=len(rows),protected_examples=len(protected),protected_inequalities=len(C),results=results),indent=2),encoding='utf-8')
