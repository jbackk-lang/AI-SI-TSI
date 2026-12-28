from pathlib import Path
import torch,json
from system import TSISystem
R=Path(__file__).parent;torch.set_num_threads(1)
models={'active2500':TSISystem().language,'candidate4500':TSISystem(R/'artifacts/direct_vector_core_balanced_replay/step_4500.pt').language}
v=torch.load(R/'artifacts/direct_vector_core_continuation/independent_vector_test.pt',weights_only=True);s=torch.load(R/'artifacts/direct_vector_core/operation_signals.pt',weights_only=True);report={}
for key,m in models.items():
 with torch.no_grad():p=m.operate_vectors(s['vectors'][v['kind']],v['left'],v['right'])
 errors=(p-v['target']).norm(dim=-1)/v['target'].norm(dim=-1).clamp_min(1e-6)
 report[key]={name:float(errors[v['kind']==i].mean()) for i,name in enumerate(s['names'])}
report['scope']='Same previously exposed1200 vector retention cases, not new independent test; per-operation means not individual nonregression proof'
(R.parents[1]/'outputs/TSI_WEKTORY_4500_RETENCJA_2500.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report))
