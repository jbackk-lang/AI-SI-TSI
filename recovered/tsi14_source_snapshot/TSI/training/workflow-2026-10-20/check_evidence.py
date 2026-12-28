from pathlib import Path
import json
import torch
from tsi_shared import MatrixCore

torch.set_num_threads(1)
W=Path(__file__).resolve().parent
core=MatrixCore()
assert 'evidence.check' in core.capabilities()['available']
q={'entity':'test_sensor','relation':'has','value':'impulse','scope':'window_2'}
records=[]
for count in (0,1,8,40,62):
 for kind,signs in enumerate(([True],[False],[],[True,False])):
  distractors=[{**q,'scope':'different_'+str(i),'positive':bool(i%2),'source':'distractor_'+str(i)} for i in range(count)]
  facts=distractors+[{**q,'positive':v,'source':'target_'+str(v)} for v in signs]
  if len(facts)>64:continue
  packet={'schema':'tsi.task_matrix/1','goal':'evidence.check','interpretation':'explicit',
          'sources':['synthetic-runtime'],'slots':{'facts':facts,'query':q}}
  r=core.run(packet)['result']
  assert r['reason']==('supported','refuted','missing','conflict')[kind],r
  assert len(r['evidence'])==len(signs),r
  assert r['model_id'].startswith('TSI-SHARED-EVIDENCE-'),r
  records.append({'facts':len(facts),'expected':('supported','refuted','missing','conflict')[kind],
                  'neural_reason':r['neural_reason'],'audit':r['audit'],'passed':True})
for field in ('entity','relation','value','scope'):
 f={**q,field:'different','positive':True,'source':'near-miss'}
 r=core.run({'schema':'tsi.task_matrix/1','goal':'evidence.check','interpretation':'explicit',
             'sources':['near-miss'],'slots':{'facts':[f],'query':q}})['result']
 assert r['reason']=='missing'
 records.append({'case':'mismatched_'+field,'passed':True,'audit':r['audit']})
report={'passed':len(records),'total':len(records),'neural_agreements':sum(r['audit']=='confirmed' for r in records),
        'records':records,'model_id':r['model_id']}
(W/'evidence-runtime-report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='records'}))
