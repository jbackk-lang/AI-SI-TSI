from pathlib import Path
import torch,json,numpy as np
from scipy import sparse
from scipy.optimize import linprog
ROOT=Path(__file__).parent;OUT=ROOT.parents[1]/'outputs/TSI_REPREZENTACJA_GLOBALNA_WYKONALNOSC.json';STORE=ROOT/'artifacts/global_linear_feasibility'
if OUT.exists() or STORE.exists():raise RuntimeError('Existing global diagnostic')
STORE.mkdir();c=torch.load(ROOT/'artifacts/expanded_protection_cache/cache.pt',weights_only=True);sets={k:[] for k in ['operator_errors','argument_single_occurrence_errors','argument_all_errors']};counts={'operator_wrong_rows':0,'argument_wrong_slots':0,'single_occurrence_wrong_slots':0,'multiple_occurrence_wrong_slots':0}
for e in c['examples']:
 gold=e['row']['operator'];phi=e['pool'].numpy();op=e['op'].numpy();p=e['pointer'].numpy();z=e['tokenfeatures'].numpy()
 if int(op.argmax())!=gold:
  counts['operator_wrong_rows']+=1
  for wrong in range(7):
   if wrong==gold:continue
   v=np.zeros(295);v[gold*32:(gold+1)*32]=phi;v[wrong*32:(wrong+1)*32]-=phi;v[224+gold]=1;v[224+wrong]=-1;sets['operator_errors'].append((v,1e-4-(op[gold]-op[wrong])))
 for slot,name in enumerate(e['names']):
  good=[i for i,t in enumerate(e['tokens']) if t[0]==name]
  if int(p[slot].argmax()) in good:continue
  counts['argument_wrong_slots']+=1;counts['single_occurrence_wrong_slots' if len(good)==1 else 'multiple_occurrence_wrong_slots']+=1;winner=max(good,key=lambda k:p[slot,k])
  for wrong in range(len(e['tokens'])):
   if wrong in good or p[slot,wrong]<=-1e3:continue
   v=np.zeros(295);v[231+slot*32:231+(slot+1)*32]=z[winner]-z[wrong];item=(v,1e-4-(p[slot,winner]-p[slot,wrong]));sets['argument_all_errors'].append(item)
   if len(good)==1:sets['argument_single_occurrence_errors'].append(item)
sets['joint_all_errors']=sets['operator_errors']+sets['argument_all_errors'];report={'scope':'Read-only bounded global TRAIN component-error feasibility on1757 savedrows/frozenfeatures/295affineheads; no selectednear-margin targets, no SGD, no inference solver. Errors-only vs plus1039 protection positive1e-4. Fixed source-best alias witness conservative for multiple occurrences; single-occurrence pointer constraints exact. Does not require preservation of alreadycorrectcomponents on partiallywrong unprotectedrows, and does not prove all fullparses/generality. Timeout unresolved; infeasible restricted to this affine readout/features.', 'counts':counts,'results':[]};eye=np.eye(295);norm=sparse.hstack([sparse.csr_matrix(np.vstack([eye,-eye])),-np.ones((590,1))],format='csr')
for group,items in sets.items():
 for protected in [False,True]:
  C=np.array([x[0] for x in items]).reshape(-1,295);b=np.array([x[1] for x in items])
  if protected:C=np.vstack([C,c['constraint_matrix'].numpy()]);b=np.r_[b,c['constraint_rhs'].numpy()+1e-4]
  A=sparse.vstack([sparse.hstack([-sparse.csr_matrix(C),sparse.csr_matrix((len(C),1))]),norm],format='csr');r=linprog(np.r_[np.zeros(295),1.],A_ub=A,b_ub=np.r_[-b,np.zeros(590)],bounds=[(None,None)]*295+[(0,None)],method='highs',options={'time_limit':20.,'primal_feasibility_tolerance':1e-8,'dual_feasibility_tolerance':1e-8});item={'component_set':group,'with_protection':protected,'inequalities':len(C),'status':int(r.status),'message':r.message}
  if r.success:
   v=r.x[:295];item.update(linf=float(abs(v).max()),l2=float(np.linalg.norm(v)),minimum_slack=float((C@v-b).min()));assert item['minimum_slack']>=-1e-7;torch.save({'diagnostic_head_vector':torch.tensor(v),'source_sha':c['source_sha'],'scope':'Feasibility vector ONLY not modelcheckpoint/inference'},STORE/(group+('_protected' if protected else '_alone')+'.pt'))
  report['results'].append(item);OUT.write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(item),flush=True)
