from pathlib import Path
import torch,json,numpy as np,hashlib
from scipy.optimize import linprog
from scipy import sparse
from system import TSISystem
ROOT=Path(__file__).parent;torch.set_num_threads(1);OUT=ROOT.parents[1]/'outputs/TSI_ARGUMENTY_BAZY_CECH_WYKONALNOSC.json';STORE=ROOT/'artifacts/pointer_feature_basis_diagnostic'
if OUT.exists() or STORE.exists():raise RuntimeError('Existing featurebasisdiagnostic')
STORE.mkdir();c=torch.load(ROOT/'artifacts/expanded_protection_cache/cache.pt',weights_only=True);source=ROOT/'artifacts/best/word_operator_control_50.pt';assert hashlib.sha256(source.read_bytes()).hexdigest()==c['source_sha'];teacher=TSISystem(source).language;teacher.eval();hs=[];difference=0.
with torch.no_grad():
 for start in range(0,len(c['examples']),64):
  ee=c['examples'][start:start+64];o,p,t=teacher([e['row']['text'] for e in ee]);h=teacher.context_states['sequence']
  for j,e in enumerate(ee):
   n=len(e['tokens']);assert t[j]==e['tokens'];hs.append(h[j,:n].double());mask=e['pointer']>-1e3;difference=max(difference,float((p[j,:,:n].double()-e['pointer'])[mask].abs().max()))
torch.save({'source_context_features':hs,'source_sha':c['source_sha'],'encoder_sha':c['encoder_sha'],'scope':'TRAIN diagnosticfeaturecache only'},STORE/'context_features.pt')
report={'scope':'READONLY TRAIN single-occurrence argument errors + SOURCEcorrectsingle-occurrence protection. Same examples/margins1e-4/alllegalcompetitors; compare existingfrozen relational32 vs existingfrozen recurrent128 vs concatenated160 features. No architecture created/training or TESTlabels. Dimensionchangesreadoutcapacity; not isolated mechanism, LPvectorsdiagnosticnotinference. Cached baseline logits from previousfeaturecache; featureextractdifference reported, nativevalidationrequired for performance claims.','source_sha':c['source_sha'],'encoder_sha':c['encoder_sha'],'maximum_native_vs_cached_pointer_difference':difference,'queries':[]}
for basis in ['relational32','source_context128','concatenated160']:
 dim={'relational32':32,'source_context128':128,'concatenated160':160}[basis];matrix=[];rhs=[];slots=0
 for idx,e in enumerate(c['examples']):
  p=e['pointer'].numpy();relation=e['tokenfeatures'];features=relation if basis=='relational32' else hs[idx] if basis=='source_context128' else torch.cat([relation,hs[idx]],-1);z=features.numpy()
  for slot,name in enumerate(e['names']):
   good=[i for i,t in enumerate(e['tokens']) if t[0]==name]
   if len(good)!=1:continue
   winner=good[0];wrong=int(p[slot].argmax())!=winner
   if not(wrong or e['correct']):continue
   slots+=1
   for k in range(len(e['tokens'])):
    if k==winner or p[slot,k]<=-1e3:continue
    v=np.zeros(2*dim);v[slot*dim:(slot+1)*dim]=z[winner]-z[k];matrix.append(v);rhs.append(1e-4-(p[slot,winner]-p[slot,k]))
 C=np.array(matrix);b=np.array(rhs);n=2*dim;eye=np.eye(n);A=sparse.vstack([sparse.hstack([-sparse.csr_matrix(C),sparse.csr_matrix((len(C),1))]),sparse.hstack([sparse.csr_matrix(np.vstack([eye,-eye])),-np.ones((2*n,1))])],format='csr');r=linprog(np.r_[np.zeros(n),1.],A_ub=A,b_ub=np.r_[-b,np.zeros(2*n)],bounds=[(None,None)]*n+[(0,None)],method='highs',options={'time_limit':20.,'primal_feasibility_tolerance':1e-8,'dual_feasibility_tolerance':1e-8});entry={'basis':basis,'prospective_head_parameters':n,'slots':slots,'inequalities':len(C),'status':int(r.status),'message':r.message}
 if r.success:
  entry.update(linf=float(abs(r.x[:n]).max()),minimum_slack=float((C@r.x[:n]-b).min()));assert entry['minimum_slack']>=-1e-7;torch.save({'diagnostic_vector':torch.tensor(r.x[:n]),'basis':basis,'source_sha':c['source_sha'],'scope':'No modelcheckpoint'},STORE/(basis+'.pt'))
 report['queries'].append(entry);OUT.write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(entry),flush=True)
