from pathlib import Path
import torch,json
from system import TSISystem
R=Path(__file__).parent;torch.set_num_threads(1);g=torch.Generator().manual_seed(621938475);n=1200;k=torch.arange(n)%6
l=torch.randn(n,96,generator=g);r=torch.randn(n,96,generator=g)
l=l/l.norm(dim=-1,keepdim=True)*(.3+1.7*torch.rand(n,1,generator=g));r=r/r.norm(dim=-1,keepdim=True)*(.3+1.7*torch.rand(n,1,generator=g));targets=torch.stack([1.5*l,.5*l,l+r,l-r,(l+r)/2,torch.roll(l,1,-1)])[k,torch.arange(n)]
s=torch.load(R/'artifacts/direct_vector_core/operation_signals.pt',weights_only=True);errors={};report={}
for name,path in [('active2500',None),('parent9150',R/'artifacts/direct_vector_core_large256_learning/step_9150.pt'),('candidate10150',R/'artifacts/direct_vector_core_large256_continuation/step_10150.pt')]:
 m=TSISystem(path).language
 with torch.no_grad():p=m.operate_vectors(s['vectors'][k],l,r)
 e=(p-targets).norm(dim=-1)/targets.norm(dim=-1).clamp_min(1e-6);errors[name]=e
 report[name]={op:dict(mean=float(e[k==i].mean()),maximum=float(e[k==i].max())) for i,op in enumerate(s['names'])}
report['individual_change_vs_active']={op:dict(improved=int(((errors['candidate10150']<errors['active2500']-1e-6)&(k==i)).sum()),worsened=int(((errors['candidate10150']>errors['active2500']+1e-6)&(k==i)).sum()),maximum_error_increase=float((errors['candidate10150']-errors['active2500'])[k==i].max())) for i,op in enumerate(s['names'])}
report['scope']='Previously exposed matched1200 retention vectors seed621938475, same in-distribution norms. Approximate transforms; means not individual preservation. No test used training.'
(R.parents[1]/'outputs/TSI_WEKTORY_256_10150_RETENCJA.json').write_text(json.dumps(report,indent=2),encoding='utf-8');torch.save(dict(kind=k,left=l,right=r,target=targets,errors=errors),R/'artifacts/direct_vector_core_large256_continuation/matched_retention.pt');print(json.dumps(report))
