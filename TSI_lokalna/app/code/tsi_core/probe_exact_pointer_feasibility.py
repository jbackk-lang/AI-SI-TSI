from pathlib import Path
import torch,json,numpy as np
from scipy.optimize import linprog
from scipy import sparse
ROOT=Path(__file__).parent;OUT=ROOT.parents[1]/'outputs/TSI_ARGUMENTY_DOKLADNA_WYKONALNOSC.json'
if OUT.exists():raise RuntimeError('Completed exact pointerdiagnostic')
c=torch.load(ROOT/'artifacts/expanded_protection_cache/cache.pt',weights_only=True);wrong=[];protected_single=[];protected_alias=[];counts={'wrong_single_slots':0,'protected_single_slots':0,'protected_multiple_slots':0}
for e in c['examples']:
 p=e['pointer'].numpy();z=e['tokenfeatures'].numpy()
 for slot,name in enumerate(e['names']):
  good=[i for i,t in enumerate(e['tokens']) if t[0]==name];winner=max(good,key=lambda i:p[slot,i]);incorrect=int(p[slot].argmax()) not in good
  if incorrect and len(good)==1:target=wrong;counts['wrong_single_slots']+=1
  elif e['correct']:
   target=protected_single if len(good)==1 else protected_alias;counts['protected_single_slots' if len(good)==1 else 'protected_multiple_slots']+=1
  else:continue
  for k in range(len(e['tokens'])):
   if k in good or p[slot,k]<=-1e3:continue
   v=np.zeros(64);v[slot*32:(slot+1)*32]=z[winner]-z[k];target.append((v,1e-4-(p[slot,winner]-p[slot,k])))
report={'scope':'READONLY TRAIN pointer64 affine feasibility. All incorrect SINGLE-occurrence requiredslots vs protected SOURCEwhole-parse-correct slots, split singleoccurrence(EXACTsemantic) and fixedaliaswitness(CONSERVATIVE). Unaryunusedheadignored, sameargumentvalid. No TESTgold/training/inference. Operatorvars omitted independent of pointerhead. Infeasibility pertains fixed32features/affinepointerhead only.','counts':counts,'queries':[]}
for name,items in [('wrong_single_alone',wrong),('wrong_plus_exact_single_protection',wrong+protected_single),('wrong_plus_all_protection_alias_conservative',wrong+protected_single+protected_alias)]:
 C=np.array([i[0] for i in items]);b=np.array([i[1] for i in items]);eye=np.eye(64);A=sparse.vstack([sparse.hstack([-sparse.csr_matrix(C),sparse.csr_matrix((len(C),1))]),sparse.hstack([sparse.csr_matrix(np.vstack([eye,-eye])),-np.ones((128,1))])],format='csr');r=linprog(np.r_[np.zeros(64),1.],A_ub=A,b_ub=np.r_[-b,np.zeros(128)],bounds=[(None,None)]*64+[(0,None)],method='highs',options={'time_limit':20.,'primal_feasibility_tolerance':1e-8,'dual_feasibility_tolerance':1e-8});entry={'query':name,'constraints':len(C),'status':int(r.status),'message':r.message}
 if r.success:entry.update(linf=float(abs(r.x[:64]).max()),minimum_slack=float((C@r.x[:64]-b).min()))
 elif r.status==2:
  # Independent phase-I: minimum uniform violation, not reclassifying timeouts.
  q=linprog(np.r_[np.zeros(64),1.],A_ub=sparse.hstack([-sparse.csr_matrix(C),-np.ones((len(C),1))],format='csr'),b_ub=-b,bounds=[(None,None)]*64+[(0,None)],method='highs',options={'time_limit':20.,'primal_feasibility_tolerance':1e-8,'dual_feasibility_tolerance':1e-8});entry['phase1_status']=int(q.status)
  if q.success:entry['minimum_uniform_violation']=float(q.x[-1]);entry['phase1_minimum_slack']=float((C@q.x[:64]+q.x[-1]-b).min())
 report['queries'].append(entry);OUT.write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(entry),flush=True)
