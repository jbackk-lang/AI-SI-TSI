from pathlib import Path
import torch,numpy as np,json,os
from scipy import sparse
from scipy.optimize import linprog
from system import TSISystem
from word_relational_residual import WordRelationalResidual
from semantic_pointer_training import semantic_pointer_correct
ROOT=Path(__file__).parent;torch.set_num_threads(1);OUT=ROOT.parents[1]/'outputs/TSI_OCHRONA_DODATNI_MARGINES.json';STORE=ROOT/'artifacts/protection_margin_repair'
if OUT.exists() or STORE.exists():raise RuntimeError('Existing margin repair, inspect before duplicate')
STORE.mkdir();cache=torch.load(ROOT/'artifacts/expanded_protection_cache/cache.pt',weights_only=True);cp=torch.load(ROOT/'artifacts/expanded_protection_heads/expanded_protection/step_50.pt',weights_only=True);C=cache['constraint_matrix'].numpy();b=cache['constraint_rhs'].numpy()+1e-4;w=cp['head_vector'].numpy();assert np.min(-b)>0;eye=np.eye(295);A=sparse.vstack([sparse.hstack([-sparse.csr_matrix(C),sparse.csr_matrix((len(C),1))]),sparse.hstack([sparse.csr_matrix(np.vstack([eye,-eye])),-np.ones((590,1))])],format='csr');r=linprog(np.r_[np.zeros(295),1.],A_ub=A,b_ub=np.r_[-b,w,-w],bounds=[(None,None)]*295+[(0,None)],method='highs',options={'time_limit':30.,'primal_feasibility_tolerance':1e-8,'dual_feasibility_tolerance':1e-8});report={'scope':'Single TRAIN-only closest L-infinity projection of saved295headvector with uniform1e-4 positive margin on1039 protected TRAIN cases. No epochs, no TEST labels or inference solver, no activation. Not a repair of OOD regressions.','status':int(r.status),'message':r.message,'margin':1e-4,'layouts':{}}
if r.success:
 v=torch.tensor(r.x[:295]);report['distance_linf']=float(abs(r.x[:295]-w).max());report['minimum_slack']=float((C@r.x[:295]-b).min());assert report['minimum_slack']>=-1e-7
 weights={k:t.clone() for k,t in cp['weights'].items()};weights['relation_operator.weight']=v[:224].reshape(7,32).float();weights['relation_operator.bias']=v[224:231].float();weights['relation_arguments.weight']=v[231:].reshape(2,32).float();core=TSISystem(ROOT/'artifacts/best/word_operator_control_50.pt')
 for layout in ['cold_all','warm_protected_first','singleton_words_first']:
  m=WordRelationalResidual(core.language.memory);m.load_trainable_state(weights);m.relational_enabled=True;m.eval()
  if layout=='warm_protected_first':
   with torch.no_grad():
    for start in range(0,len(cache['protected_ids']),64):m([cache['examples'][i]['row']['text'] for i in cache['protected_ids'][start:start+64]])
  if layout=='singleton_words_first':
   for word in dict.fromkeys(w[0] for e in cache['examples'] for w in e['tokens']):m.vectors([word])
  flags=[]
  with torch.no_grad():
   for start in range(0,len(cache['examples']),64):
    rr=[e['row'] for e in cache['examples'][start:start+64]];o,p,t=m([x['text'] for x in rr]);req=torch.tensor([[True,x['operator'] not in [0,6]] for x in rr]);flags.extend(((o.argmax(-1)==torch.tensor([x['operator'] for x in rr]))&semantic_pointer_correct(p,t,rr,req)).tolist())
  report['layouts'][layout]={'correct':sum(flags),'protected_lost':sum(not flags[i] for i in cache['protected_ids']),'gained':sum(not e['correct'] and f for e,f in zip(cache['examples'],flags))};print(json.dumps({layout:report['layouts'][layout]}),flush=True)
 state=dict(cp);state.update(weights=weights,head_vector=v,repair_kind='singleTRAINmarginprojection',training_optimizer_resume_valid=False,parent_checkpoint=str(ROOT/'artifacts/expanded_protection_heads/expanded_protection/step_50.pt'),repair_margin=1e-4,scope='Diagnostic numerical repair only; oldOODretention failed, NOT deployment candidate');torch.save(state,STORE/'diagnostic_margin_repaired.pt')
OUT.write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
