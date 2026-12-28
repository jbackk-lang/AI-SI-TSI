"""Bounded practice checks: equation steps and antiderivatives."""
import re
import sympy as s

def normalized(text):
 if not isinstance(text,str):raise ValueError('Podaj wzór.')
 for a,b in [('²','^2'),('³','^3'),('−','-'),('×','*'),('÷','/'),('π','pi')]:text=text.replace(a,b)
 return text.strip()

def domain_of(text,extras):
 import ast
 from academic import expression,X
 from sympy.calculus.util import continuous_domain
 tree=ast.parse(text.replace('^','**'),mode='eval');domain=s.S.Reals
 for node in ast.walk(tree):
  if isinstance(node,ast.BinOp) and isinstance(node.op,ast.Div):
   den=expression(ast.unparse(node.right),extra_symbols=extras)
   roots=s.solveset(den,X,domain=s.S.Reals)
   if roots.has(s.ConditionSet):raise ValueError('Nie ustalono dziedziny mianownika.')
   domain=domain-roots
  if isinstance(node,ast.Call) or isinstance(node,ast.BinOp) and isinstance(node.op,ast.Pow):
   domain=s.Intersection(domain,continuous_domain(expression(ast.unparse(node),extra_symbols=extras),X,s.S.Reals))
 return domain

def check(request):
 mode=request.get('mode')
 if mode=='steps':
  from reasoning_audit import audit
  steps=request.get('steps','');baseline=request.get('baseline','')
  if not isinstance(steps,str) or not isinstance(baseline,str):raise ValueError('Podaj równania w osobnych wierszach.')
  lines=[v.strip() for v in steps.splitlines() if v.strip()]
  offset=0
  if baseline and (not lines or re.sub(r'\s','',lines[0])!=re.sub(r'\s','',baseline)):
   lines.insert(0,baseline);offset=1
  result=audit({'mode':'steps','domain':request.get('domain','real'),'steps':'\n'.join(lines)})
  issue=next((row for row in result['records'] if row['status']!='confirmed'),None)
  category=None
  if issue:
   category='equivalence'
   if issue.get('lost_solutions') not in (None,'EmptySet'):category='lost_solutions'
   elif issue.get('introduced_solutions') not in (None,'EmptySet'):category='introduced_solutions'
  return {'task':'study_check','kind':'steps','status':result['status'],'first_issue':dict(issue,line=issue['step']-offset) if issue else None,'category':category,'anchored':bool(baseline),'line_offset':offset,'audit':result}
 if mode=='primitive':
  from academic import expression,X
  from sympy.calculus.util import continuous_domain
  C=s.Symbol('C',real=True)
  source=normalized(request.get('expression',''));answer=normalized(request.get('candidate',''))
  f=expression(source);candidate=expression(answer,extra_symbols={'C':C})
  derivative=s.diff(candidate,X);difference=s.simplify(derivative-f)
  try:
   needed=domain_of(source,{});actual=domain_of(answer,{'C':C})
  except (ValueError,NotImplementedError):return {'task':'study_check','kind':'primitive','status':'unknown','reason':'Nie udało się potwierdzić dziedziny podanego wzoru.','derivative':str(derivative),'category':'calculus'}
  if difference==0:
   covered=s.simplify(needed-actual)==s.S.EmptySet
   return {'task':'study_check','kind':'primitive','status':'confirmed' if covered else 'partial_domain','derivative':str(derivative),'integrand_domain':str(needed),'candidate_domain':str(actual),'reason':'Pochodna jest zgodna z funkcją podcałkową.' if covered else 'Pochodna jest zgodna, ale wzór nie obejmuje całej dziedziny funkcji podcałkowej.','category':None if covered else 'domain'}
  witness=None
  for constant in [0,1]:
   for value in [0,1,-1,2,-2,s.Rational(1,2)]:
    if needed.subs(C,constant).contains(value)!=s.true or actual.subs(C,constant).contains(value)!=s.true:continue
    residual=s.simplify(difference.subs({X:value,C:constant}))
    if residual.is_zero is False and residual.is_finite is True:witness={'x':str(value),'C':str(constant),'derivative':str(derivative.subs({X:value,C:constant})),'integrand':str(f.subs(X,value))};break
   if witness:break
  return {'task':'study_check','kind':'primitive','status':'refuted' if witness else 'unknown','derivative':str(derivative),'counterexample':witness,'reason':'Pochodna podanego wzoru różni się od funkcji podcałkowej.' if witness else 'Nie udało się potwierdzić równości pochodnej i funkcji podcałkowej.','category':'calculus'}
 raise ValueError('Wybierz sprawdzanie kroków albo funkcji pierwotnej.')
