from pathlib import Path
import sys,json,time
W=Path(__file__).resolve().parent;root=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));sys.path.insert(0,str(root))
from integrated_math import MathService
service=MathService(root/'integrated_math');results=[]
cases=[('story_first','story',dict(description='Dwie liczby mają sumę 13 i iloczyn 40.')),('story_repeat1','story',dict(description='Dwie liczby mają sumę 13 i iloczyn 40.')),('story_repeat2','story',dict(description='Dwie liczby mają sumę 13 i iloczyn 40.')),('story_changed','story',dict(description='Dwie liczby mają sumę 11 i iloczyn 30.')),('equation','solve',dict(instruction='rozwiąż',expression='x-8=0')),('geometry','foundations',dict(action='geometry_teacher',shape='rectangle',goal='area',unit='cm',data=dict(a='4',b='3'))),('integral','academic',dict(task='integral',expression='x^2',mode='definite',lower='0',upper='3'))]
try:
 for label,operation,params in cases:
  start=time.monotonic();result=service.run(operation,params);seconds=time.monotonic()-start
  if label.startswith('story'):
   expected=['5','6'] if label=='story_changed' else ['5','8'];assert sorted(result['algebraic_roots'])==expected,result
   assert result['validator_agrees'] and all(c['domain_valid'] and set(c['residuals'])=={'0'} for c in result['substitution_checks'])
  elif label=='equation':assert result['solutions']==['8'],result
  elif label=='geometry':assert result['exact']=='12',result
  else:assert result['result']=='9',result
  row=dict(name=label,seconds=round(seconds,4),passed=True);results.append(row);print(json.dumps(row),flush=True)
  (W/'persistent-math-performance.json').write_text(json.dumps(dict(tests=results),indent=2),encoding='utf-8')
finally:service.close()
