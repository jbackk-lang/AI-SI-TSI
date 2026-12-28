"""Application-level calls, with actual neural-path hooks and exact-tool outputs."""
from pathlib import Path
import sys,json,tempfile
root=Path(sys.argv[1]);sys.path[:0]=[str(root),str(root/'code/manager')]
import torch
torch.set_num_threads(2)
from tsi_shared import MatrixCore
core=MatrixCore();service=core.handlers['evidence.check'];service.load();calls=[0,0]
def count(which):
    def hook(m,i,o):calls[which]+=1
    return hook
hooks=[c.base.blocks.register_forward_hook(count(i)) for i,c in enumerate(service.model.source.cores)]
records=[]
def execute(goal,slots):return core.run({'schema':'tsi.task_matrix/1','goal':goal,'slots':slots,'sources':['integration-synthetic'],'interpretation':'explicit'})
for domain in ('math-validator','muz-budget'):
    query={'entity':'result','relation':'verified','value':'explicit-value','scope':domain}
    positive={**query,'positive':True,'source':'synthetic-positive'};negative={**query,'positive':False,'source':'synthetic-negative'}
    for facts,reason,state in [([positive],'supported','T'),([negative],'refuted','F'),([],'missing','U'),([positive,negative],'conflict','U'),([positive]*64,'supported','T')]:
        r=execute('evidence.check',{'facts':facts,'query':query})['result']
        assert r['neural_reason']==reason and r['audit']=='confirmed' and r['state']==state,r
        records.append({'domain':domain,'reason':reason,'state':state,'facts':len(facts),'model_id':r['model_id'],'neural_reason':r['neural_reason'],'audit':r['audit']})
for h in hooks:h.remove()
assert all(calls)
# Existing mathematical tool really runs through the application's task protocol.
r=execute('math.linear',{'variables':[{'id':'x','unit':'1'},{'id':'y','unit':'1'}],'relations':[{'coefficients':{'x':'1','y':'1'},'rhs':'13','unit':'1','source':'given-sum'},{'coefficients':{'x':'1','y':'-1'},'rhs':'3','unit':'1','source':'given-difference'}]})
assert r['result']['values']['x']['exact']=='8' and r['result']['values']['y']['exact']=='5'
# Unchanged budget engine gets explicit synthetic records, not a canned result.
budget={'records':[{'date':'2026-10-01','amount_gr':800000,'currency':'PLN','counterparty':'TEST','description':'test salary','balance_gr':None}]}
b=execute('muz.budget',{'context':budget,'today':'2026-10-22','profile':{'synthetic':True},'command':'budget'})
assert b['status']=='needs_data' and b['result']['plan']['balance_gr'] is None and b['result']['external_actions']==[],b
result={'application':root.name,'passed':True,'evidence_cases':records,'active_core_calls':calls,'actual_linear_result':r,'actual_budget_result':b,'model_id':service.meta['model_id'],'scope':'Real installed application protocol on synthetic inputs; not a test of free-language understanding'}
print(json.dumps(result,ensure_ascii=False),flush=True)
