from pathlib import Path
import sys,json,math,tempfile
from fractions import Fraction
from datetime import date
import torch
torch.set_num_threads(1)
W=Path(__file__).resolve().parent;B=Path('C:/Users/jback/Downloads/a')
sys.path[:0]=[str(W),str(B/'TSI-math-validator-5/code/manager'),str(B/'Al-SI/TSI'),str(B/'TSI-MUZ')]
from tsi_shared.adapters import create_core
from muz.adapter.csv_import import LSFRecord

def context(key):
    assert key=='budget-snapshot-v1'
    rows=[LSFRecord(date(2026,10,1),500000,'PLN','SALARY','salary','',None,'synthetic','a'),
          LSFRecord(date(2026,10,14),-2500,'PLN','SHOP','food','',600000,'synthetic','b')]
    return dict(records=rows,streams=[],monthly=[],th_sha='test',vendor_sha='test')

core=create_core(academic=True,signal_root=B/'Al-SI/TSI',context_loader=context)
def packet(goal,slots):return {'schema':'tsi.task_matrix/1','goal':goal,'sources':['snapshot-v1'],'interpretation':'explicit','slots':slots}
def step(name,request,verify):return {'id':name,'request':request,'verify':verify,'effect':'read_only'}
def matmul(a,b):return [[sum(Fraction(x)*Fraction(y) for x,y in zip(row,col)) for col in zip(*b)] for row in a]

def matrix_check(req,res):
    p=req['slots']['params'];r=res.get('result',{});out=r.get('result');a=p['a']
    try:
        if p['operation']=='inverse':expected=[[Fraction(int(i==j)) for j in range(len(a))] for i in range(len(a))];passed=matmul(a,out)==expected
        else:passed=matmul(a,p['b'])==[[Fraction(v) for v in row] for row in out]
    except (TypeError,ValueError,ZeroDivisionError):passed=False
    return {'passed':bool(passed),'reason':'independent_fraction_matrix_product'}

def budget_check(req,res):
    r=res.get('result',{});p=r.get('plan',{})
    return {'passed':r.get('status')=='draft_ready' and r.get('external_actions')==[] and
            sum(p.get(k,0) for k in ('reserve_gr','allowance_gr','to_fund_gr','to_buffer_gr','to_debt_gr','left_gr'))==p.get('balance_gr'),
            'reason':'balanced_budget_draft'}

def signal_check(req,res):
    r=res.get('result',{});return {'passed':set(r.get('patterns',[]))==set(req['slots']['expected_patterns']) and r.get('validated_length') is True,
                                  'reason':'synthetic_component_ground_truth'}

a=[[2,1],[1,1]]
tutor={'schema':'tsi.workflow/1','goal':'Find an inverse and check it by multiplication', 'steps':[
    step('inverse',packet('math.academic',{'task':'matrix','params':{'operation':'inverse','a':a}}),'matrix'),
    step('multiply',packet('math.academic',{'task':'matrix','params':{'operation':'multiply','a':a,'b':{'$step':'inverse.result.result'}}}),'matrix')]}
budget={'schema':'tsi.workflow/1','goal':'Prepare a budget draft and calculate an additional-cost scenario', 'steps':[
    step('draft',packet('muz.budget',{'context':'budget-snapshot-v1','today':'2026-10-16','profile':{'synthetic':True,'saldo_zl':6000},'command':'budget'}),'budget'),
    step('scenario',packet('math.linear',{'variables':[{'id':'left','unit':'gr'},{'id':'after_cost','unit':'gr'}], 'relations':[
        {'coefficients':{'left':1},'rhs':{'$step':'draft.result.plan.left_gr'},'unit':'gr','source':'verified-budget-draft'},
        {'coefficients':{'left':1,'after_cost':-1},'rhs':20000,'unit':'gr','source':'explicit-synthetic-cost'}]}),'linear_exact')]}
signal={'schema':'tsi.workflow/1','goal':'Compare two synthetic signal windows', 'steps':[
    step('window1',packet('signal.analyze',{'values':[i/127 for i in range(128)],'expected_patterns':['trend']}),'signal'),
    step('window2',packet('signal.analyze',{'values':[math.sin(2*math.pi*i/16) for i in range(128)],'expected_patterns':['periodic']}),'signal')]}
results=[]
with tempfile.TemporaryDirectory(prefix='tsi-multistep-') as temporary:
    runner=core.workflow_runner(temporary,engine_revision='multistep-tools-v1',verifiers={'matrix':matrix_check,'budget':budget_check,'signal':signal_check})
    for name,p in [('tutor',tutor),('budget',budget),('signal',signal)]:
        paused=runner.run(name,p,{'source_revision':'snapshot-v1'},max_steps=1)
        assert paused['status']=='paused' and paused['executions']==1
        # Reconstruct the runner to exercise saved state instead of object memory.
        resumed=core.workflow_runner(temporary,engine_revision='multistep-tools-v1',verifiers={'matrix':matrix_check,'budget':budget_check,'signal':signal_check})
        r=resumed.run(name,p,{'source_revision':'snapshot-v1'})
        assert r['status']=='completed' and r['executions']==2,r
        results.append({'role':name,'status':r['status'],'executions':r['executions'],'records':r['records']})
report={'passed':len(results),'total':3,'scope':'Explicit two-step synthetic plans with pause/restart; no free-language planning or external actions.','results':results}
(W/'multistep-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='results'}))
