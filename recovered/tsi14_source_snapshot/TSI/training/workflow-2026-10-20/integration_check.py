"""Real specialists with synthetic inputs. No bank files or external actions."""
from pathlib import Path
import sys, json, math
from datetime import date

W=Path(__file__).resolve().parent
BASE=Path('C:/Users/jback/Downloads/a')
sys.path[:0]=[str(W), str(BASE/'TSI-math-validator-5/code/manager'), str(BASE/'Al-SI/TSI'), str(BASE/'TSI-MUZ')]
import torch
torch.set_num_threads(1)
from tsi_shared.adapters import create_core
from muz.adapter.csv_import import LSFRecord

def load_context(identifier):
    if identifier != 'synthetic-budget': raise ValueError('Unknown context identifier')
    record=LSFRecord(date(2026,10,1),800000,'PLN','TEST','salary','',None,'test','test')
    return dict(records=[record],streams=[],monthly=[],th_sha='test',vendor_sha='test')

core=create_core(academic=True,signal_root=BASE/'Al-SI/TSI',context_loader=load_context)
def run(goal,slots):
    return core.run({'schema':'tsi.task_matrix/1','goal':goal,'slots':slots,
                     'sources':['synthetic-integration'], 'interpretation':'explicit'})

records=[]
r=run('math.academic',{'task':'matrix','params':{'operation':'det','a':[[2,1],[3,4]]}})
assert r['result']['result']=='5',r
records.append({'case':'actual determinant adapter','passed':True,'response':r})
r=run('math.academic',{'task':'integral','params':{'expression':'x^2','lower':'0','upper':'3','mode':'definite'}})
records.append({'case':'actual integral adapter','response':r})
# Assert against the actual tool field, not just successful dispatch.
assert str(r['result'].get('result'))=='9',r
records[-1]['passed']=True
r=run('signal.analyze',{'values':[math.sin(2*math.pi*i/16) for i in range(128)]})
assert r['result']['model_id'].startswith('TSI-SIGNALS-') and r['result']['validated_length'],r
assert 'periodic' in r['result']['patterns'],r
records.append({'case':'actual trained signal model','passed':True,'response':r})
r=run('muz.budget',{'context':'synthetic-budget','today':'2026-10-16','profile':{'synthetic':True},'command':'budget'})
assert r['status']=='needs_data' and r['result']['external_actions']==[],r
assert r['result']['plan']['balance_gr'] is None,r
records.append({'case':'actual MUZ budget adapter','passed':True,'response':r})
report={'passed':len(records),'total':4,'records':records,'capabilities':core.capabilities()}
(W/'integration-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
print(json.dumps({'passed':len(records),'total':4}))
