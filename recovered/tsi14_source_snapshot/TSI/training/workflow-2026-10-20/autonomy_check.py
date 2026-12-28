"""Bounded execution benchmark with real specialists and explicit plans."""
from pathlib import Path
import sys,json,math,tempfile
from datetime import date
import torch
torch.set_num_threads(1)
W=Path(__file__).resolve().parent
B=Path('C:/Users/jback/Downloads/a')
sys.path[:0]=[str(W),str(B/'TSI-math-validator-5/code/manager'),str(B/'Al-SI/TSI'),str(B/'TSI-MUZ')]
from tsi_shared.adapters import create_core
from muz.adapter.csv_import import LSFRecord

def load_context(key):
    if key!='synthetic-budget-v1':raise ValueError('Unknown context revision')
    rows=[LSFRecord(date(2026,10,1),500000,'PLN','SALARY','salary','',None,'synthetic','a'),
          LSFRecord(date(2026,10,14),-2500,'PLN','GROCERIES','food','',600000,'synthetic','b')]
    return dict(records=rows,streams=[],monthly=[],th_sha='test',vendor_sha='test')

core=create_core(academic=True,signal_root=B/'Al-SI/TSI',context_loader=load_context)

def integral_check(req,res):
    from academic import expression,X
    import sympy as s
    rr=res.get('result',{});params=req['slots']['params']
    try:passed=rr.get('status')=='ok' and s.simplify(s.diff(expression(rr['result'].removesuffix(' + C')),X)-expression(params['expression']))==0
    except (KeyError,ValueError):passed=False
    return {'passed':bool(passed),'reason':'derivative_of_returned_primitive'}

def budget_check(req,res):
    r=res.get('result',{});p=r.get('plan',{})
    allocation=sum(p.get(k,0) for k in ('reserve_gr','allowance_gr','to_fund_gr','to_buffer_gr','to_debt_gr','left_gr'))
    return {'passed':r.get('status')=='draft_ready' and r.get('external_actions')==[] and not r.get('missing_data') and allocation==p.get('balance_gr'),
            'reason':'budget_draft_balance_and_completeness','allocation_gr':allocation}

def signal_check(req,res):
    r=res.get('result',{});expected=set(req['slots']['expected_patterns'])
    return {'passed':r.get('status')=='signal_analysis' and r.get('validated_length') is True and set(r.get('patterns',[]))==expected,
            'reason':'synthetic_signal_ground_truth','model_id':r.get('model_id')}

def packet(goal,slots):
    return {'schema':'tsi.task_matrix/1','goal':goal,'sources':['synthetic-benchmark-v1'],
            'interpretation':'explicit','slots':slots}

def plan(goal,steps):
    return {'schema':'tsi.workflow/1','goal':goal,'steps':[
        {'id':'step'+str(i),'request':request,'verify':verify,'effect':'read_only'}
        for i,(request,verify) in enumerate(steps)]}

cases=[]
for i,f in enumerate(('2*x','3*x^2+2','4*x^3-1','5*x^4+3*x')):
    cases.append(('tutor-'+str(i),'subject_tutor',plan('Find and check a primitive',[
        (packet('math.academic',{'task':'integral','params':{'expression':f,'mode':'indefinite'}}),'integral')])))
for i,balance in enumerate((0,1500,3000,6000)):
    cases.append(('budget-'+str(i),'budget_manager',plan('Prepare and verify a budget draft',[
        (packet('muz.budget',{'context':'synthetic-budget-v1','today':'2026-10-16',
            'profile':{'synthetic':True,'saldo_zl':balance},'command':'budget'}),'budget')])))
signals=[([i/127 for i in range(128)],['trend']),
         ([math.sin(2*math.pi*i/16) for i in range(128)],['periodic']),
         ([0.]*64+[1.]*64,['level_shift']),
         ([1. if i==64 else 0. for i in range(128)],['impulse'])]
for i,(values,expected) in enumerate(signals):
    cases.append(('signal-'+str(i),'signal_analyst',plan('Analyse a synthetic signal window',[
        (packet('signal.analyze',{'values':values,'expected_patterns':expected}),'signal')])))

results=[]
with tempfile.TemporaryDirectory(prefix='tsi-workflow-') as temporary:
    runner=core.workflow_runner(temporary,engine_revision='synthetic-benchmark-v1',
        verifiers={'integral':integral_check,'budget':budget_check,'signal':signal_check})
    for task_id,domain,p in cases:
        r=runner.run(task_id,p,{'source_revision':'synthetic-v1'})
        again=runner.run(task_id,p,{'source_revision':'synthetic-v1'})
        assert again['executions']==r['executions'],'Completed work was repeated'
        results.append({'id':task_id,'domain':domain,'status':r['status'],'executions':r['executions'],
                        'consultation':r.get('consultation'),'records':r['records']})
report={'total':len(results),'completed_without_help':sum(r['status']=='completed' for r in results),
        'consultation_requests':sum(r['status']=='needs_consultation' for r in results),
        'scope':'Synthetic explicit one-step plans; tool execution, verification and saved-state reuse, not autonomous planning or full professional roles.',
        'results':results}
(W/'autonomy-report.json').write_text(json.dumps(report,ensure_ascii=False,allow_nan=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='results'}))
