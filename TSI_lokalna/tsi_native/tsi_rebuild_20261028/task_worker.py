"""One isolated local solver invocation. It never imports a previous TSI model."""
from pathlib import Path
import contextlib,json,sys

def wire_json(value):
 from datetime import date,datetime
 from decimal import Decimal
 if isinstance(value,(date,datetime)):return value.isoformat()
 if isinstance(value,Decimal):return str(value)
 raise TypeError('Unsupported solver output type: '+type(value).__name__)

def run(request):
 operation=request['operation'];params=request['params']
 if operation=='budget':
  from datetime import date
  import hashlib,importlib.util
  config=json.loads((Path(__file__).parent/'data/tool_sources.json').read_text(encoding='utf-8'));root=Path(config['budget_root']);sys.path.insert(0,str(root))
  from muz import pipeline
  from muz.adapter.csv_import import LSFRecord
  ctx=params['context']
  if not isinstance(ctx,dict) or not isinstance(ctx.get('records'),list) or not 1<=len(ctx['records'])<=5000:raise ValueError('Budget transaction records required')
  records=[]
  for row in ctx['records']:
   if type(row.get('amount_gr')) is not int or (row.get('balance_gr') is not None and type(row['balance_gr']) is not int):raise ValueError('Use integer minor currency units')
   records.append(LSFRecord(date.fromisoformat(row['date']),row['amount_gr'],row['currency'],row['counterparty'],row.get('description',''),row.get('iban_hash',''),row.get('balance_gr'),row.get('source','explicit-context'),row.get('raw_hash',hashlib.sha256(json.dumps(row,sort_keys=True).encode()).hexdigest())))
  if (max(r.date for r in records)-min(r.date for r in records)).days>3660:raise ValueError('Budget history exceeds ten years')
  th,sha=pipeline.load_frozen(pipeline.THRESHOLDS);prepared=pipeline.prepare_records(records,None,ctx.get('contracts'),th=th,th_sha=sha);prepared['categories']=ctx.get('categories',{});prepared['inputs']={r.source:r.raw_hash for r in records}
  spec=importlib.util.spec_from_file_location('_budget_tools',root/'bridge.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
  result=module.budget_task(prepared,today=date.fromisoformat(params['today']),profile=params['profile'],command=request.get('command','Budget plan'))
  plan=result['plan'];allocated=sum(plan.get(k,0) for k in ('reserve_gr','allowance_gr','to_fund_gr','to_buffer_gr','to_debt_gr','left_gr'))
  check=dict(passed=result.get('external_actions')==[] and (plan['balance_gr'] is None or plan['balance_gr']<plan['reserve_gr'] or allocated==plan['balance_gr']),reason='budget_balance_and_no_external_actions')
  return dict(result=result,check=check)
 from task_tools import math_goal,math_check
 slots=dict(operation=operation,params=params);result=math_goal(slots)
 check=math_check({'slots':slots},{'result':result}) if result.get('status')=='solved' else dict(passed=False,reason=result.get('reason','Missing data'))
 return dict(result=result,check=check)

if __name__=='__main__':
 try:
  request=json.loads(sys.stdin.read(200001))
  with contextlib.redirect_stdout(sys.stderr):response=run(request)
  print(json.dumps(response,ensure_ascii=True,allow_nan=False,default=wire_json))
 except Exception as error:
  print(json.dumps(dict(error=str(error),error_type=type(error).__name__),ensure_ascii=True));sys.exit(1)
