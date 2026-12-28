"""Bounded mathematical tools and cross-checks for generated plans."""
from pathlib import Path
import sys,json,importlib.util

def integration():
 p=Path(__file__).resolve().parents[1]/'tsi_modules.json'
 return json.loads(p.read_text(encoding='utf-8')) if p.is_file() else {}

def ensure_math():
 if importlib.util.find_spec('academic') is not None:return
 app=Path(__file__).resolve().parents[1];config=integration()
 if 'math_manager' not in config:raise ValueError('Nie skonfigurowano narzędzi matematycznych dla tej aplikacji.')
 path=(app/config['math_manager']).resolve()
 if not (path/'academic.py').is_file():raise ValueError('Brak lokalnego narzędzia matematycznego.')
 sys.path.append(str(path))

def math_goal(slots):
 ensure_math()
 import sympy as s
 from academic import X,matrix,matrices
 from elementary_analysis import parsed
 operation,p=slots['operation'],slots['params']
 if operation in ('derivative','integral','definite','equation'):
  expression=p['expression']
  if not isinstance(expression,str) or not 1<=len(expression)<=180:raise ValueError('Podaj kompletny wzór do 180 znaków.')
 if operation=='derivative':
  f,domain=parsed(expression);value=str(s.diff(f,X));details={'domain':str(domain)}
 elif operation in ('integral','definite'):
  from integral_analysis import analyze
  r=analyze({'expression':expression,'integral_mode':'definite' if operation=='definite' else 'indefinite',
    **({k:p[k] for k in ('lower','upper')} if operation=='definite' else {})})
  if r['status']!='ok' or r['result'] is None:return {'status':'needs_data','reason':r.get('reason','Nie potwierdzono całki w podanej dziedzinie.'),'details':r}
  value=r['result'];details={'domain':r.get('domain'),'derivative_check':r['derivative_check'],'bounds':r['bounds']}
 elif operation=='equation':
  from equation_analysis import analyze
  r=analyze({'expression':expression});value=r['solution_set'];details={'domain':r['domain'],'roots':r['roots'],'checks':r['checks']}
 elif operation in ('determinant','inverse'):
  r=matrices({'a':p['matrix'],'operation':'det' if operation=='determinant' else 'inverse'})
  if r['status']!='ok':return {'status':'needs_data','reason':r.get('reason','Operacja nie jest określona dla tej macierzy.')}
  value=r['result'];details={'operation':r.get('identity_check')}
 elif operation=='verify_inverse':
  a,b=matrix(p['matrix']),matrix(p['inverse']);value=bool(a*b==s.eye(a.rows) and b*a==s.eye(a.rows));details={'left_product':str(a*b),'right_product':str(b*a)}
 else:raise ValueError('Nieobsługiwana operacja matematyczna.')
 return {'status':'solved','operation':operation,'value':value,'details':details}

def math_check(request,response):
 ensure_math()
 import sympy as s
 from academic import expression,X,matrix
 from elementary_analysis import parsed
 slots=request['slots'];operation,p=slots['operation'],slots['params'];r=response.get('result',{})
 if r.get('status')!='solved':return {'passed':False,'reason':r.get('reason',r.get('status','no_result'))}
 value=r['value']
 if operation=='derivative':
  f,_=parsed(p['expression']);passed=s.simplify(s.diff(f,X)-expression(value))==0
 elif operation=='integral':
  f,_=parsed(p['expression']);passed=s.simplify(s.diff(expression(str(value).removesuffix(' + C')),X)-f)==0
 elif operation=='definite':
  from integral_analysis import constant
  f,_=parsed(p['expression']);primitive=s.integrate(f,X);a,b=constant(p['lower']),constant(p['upper'])
  passed=s.simplify(primitive.subs(X,b)-primitive.subs(X,a)-expression(str(value)))==0
 elif operation=='equation':
  parts=p['expression'].split('=');left,domain=parsed(parts[0]);right=parsed(parts[1])[0] if len(parts)==2 else 0
  if len(parts)==2:domain=s.Intersection(domain,parsed(parts[1])[1])
  passed=str(s.solveset(left-right,X,domain=domain))==value
 elif operation=='determinant':passed=s.simplify(matrix(p['matrix']).det()-expression(str(value)))==0
 elif operation=='inverse':
  a,b=matrix(p['matrix']),matrix(value);passed=a*b==s.eye(a.rows) and b*a==s.eye(a.rows)
 elif operation=='verify_inverse':passed=value is True
 else:passed=False
 return {'passed':bool(passed),'reason':'symbolic_result_and_input_check','scope':'Tool/result check, not proof of arbitrary language interpretation.'}

def signal_check(request,response):
 r=response.get('result',{})
 return {'passed':r.get('status')=='signal_analysis' and r.get('validated_length') is True and r.get('state')=='pattern_candidate',
         'reason':'signal_window_certainty','scope':'Sampled pattern description, not physical-cause diagnosis.'}

def budget_check(request,response):
 r=response.get('result',{});p=r.get('plan',{});balance=p.get('balance_gr')
 allocation=sum(p.get(k,0) for k in ('reserve_gr','allowance_gr','to_fund_gr','to_buffer_gr','to_debt_gr','left_gr'))
 return {'passed':r.get('status')=='draft_ready' and r.get('external_actions')==[] and balance is not None and allocation==balance,
         'reason':'budget_draft_completeness_and_balance','missing_data':r.get('missing_data',[])}
