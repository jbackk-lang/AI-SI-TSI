from pathlib import Path
from datetime import date,timedelta
import sys,json,time,copy
W=Path(__file__).resolve().parent;tsi=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));muz=Path('C:/Users/jback/Downloads/a/TSI-MUZ');sys.path[:0]=[str(muz),str(tsi)]
from integrated_math import MathService
from tsi_shared.adapters import create_core
today=date.today();rows=[]
for days,amount,balance,party in [(2,300000,300000,'Test income'),(1,-2500,297500,'Test shop'),(0,-2500,295000,'Test food')]:
 rows.append(dict(date=(today-timedelta(days=days)).isoformat(),amount_gr=amount,currency='PLN',counterparty=party,description='Synthetic compatibility test',iban_hash='',balance_gr=balance,source='synthetic',raw_hash='test-'+str(days)))
context=dict(records=rows,categories={});command='Przygotuj plan budżetu';profile={'synthetic':True}
slots=dict(context=context,today=today.isoformat(),profile=profile,command=command)
expected=create_core().run(dict(schema='tsi.task_matrix/1',goal='muz.budget',slots=slots,sources=['compatibility'],interpretation='explicit'))['result']
service=MathService(tsi/'integrated_math');results=[]
try:
 result=service.run('budget',dict(context=context,command=command,profile=profile))['result']
 assert result==expected,'Shared result differs from local MUZ baseline'
 assert result['plan']['balance_gr']==295000,result
 assert result['external_actions']==[],result
 results.append(dict(test='same_budget_result_and_exact_balance',passed=True,balance_gr=295000))
 for name,change in [('fractional_grosz',lambda r:r.update(amount_gr=-2500.5)),('currency',lambda r:r.update(currency='EUR')),('future_date',lambda r:r.update(date=(today+timedelta(days=2)).isoformat()))]:
  modified=copy.deepcopy(context);change(modified['records'][-1])
  try:service.run('budget',dict(context=modified,profile=profile,command=command))
  except ValueError as error:results.append(dict(test=name,passed=True,diagnostic=str(error)))
  else:raise AssertionError('Invalid data accepted: '+name)
 # An invalid request must not poison the next valid request or the retained state.
 again=service.run('budget',dict(context=context,profile=profile,command=command))['result'];assert again==expected
 results.append(dict(test='valid_budget_after_rejections',passed=True))
finally:service.close()
(W/'muz-shared-budget-compatibility.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(results,ensure_ascii=False),flush=True)
