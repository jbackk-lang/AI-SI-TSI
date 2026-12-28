"""Integral study using original domains and exact proper-integral checks."""
import math
import sympy as s
from academic import X,expression
from elementary_analysis import parsed,normal,bounded_set

def constant(text):
 e=expression(normal(str(text)))
 if e.has(X) or e.is_real is not True or e.is_finite is not True or abs(float(e))>1000:raise ValueError('Granica musi być skończoną liczbą rzeczywistą (do ±1000), np. pi. / A bound must be a finite real number (within ±1000), e.g. pi.')
 return e

def analyze(r):
 from equation_analysis import analyze as function_study
 en=r.get('language')=='en';tr=lambda pl,eng:eng if en else pl
 raw=r.get('expression','');mode=r.get('integral_mode','indefinite')
 if mode not in ('indefinite','definite'):raise ValueError('Nieznany rodzaj całki. / Unknown integral mode.')
 f,domain=parsed(raw);a=b=None
 if mode=='definite':
  a=constant(r.get('lower',0));b=constant(r.get('upper',3));lo,hi=sorted((a,b),key=float);padding=min(max(.5,float(hi-lo)*.12),max(0,(100-float(hi-lo))/2));xmin,xmax=max(-1000,float(lo)-padding),min(1000,float(hi)+padding)
 else:xmin,xmax=float(r.get('x_min',-5)),float(r.get('x_max',5))
 study=function_study({'expression':raw,'x_min':xmin,'x_max':xmax,'language':r.get('language','pl')})
 notes=[];rows=[];result=None;area=None;status='ok';primitive=None;checked=False;primitive_domain=None
 proper=mode!='definite' or s.Interval(lo,hi).is_subset(domain) is True
 if not proper:
  status='unsupported';notes.append(tr('Przedział zawiera punkt poza dziedziną oryginalnego zapisu. To przypadek całki niewłaściwej lub nieciągłej: w tym trybie nie rozstrzygamy jej zbieżności i nie podstawiamy wartości głównej.','The interval includes a point outside the original domain. This is an improper or discontinuous case: this mode does not decide convergence or substitute a principal value.'))
 else:
  primitive=s.integrate(f,X)
  if primitive.has(s.Integral):primitive=None
  if primitive is not None:
   checked=s.simplify(s.diff(primitive,X)-f)==0
   try:
    from sympy.calculus.util import continuous_domain
    primitive_domain=s.Intersection(domain,continuous_domain(primitive,X,s.S.Reals))
   except (ValueError,NotImplementedError):pass
  if mode=='definite':
   value=s.integrate(f,(X,a,b))
   if value.has(s.Integral) or value.is_finite is not True:status='inconclusive'
   else:result=str(value)
   # Geometric area is a sum of absolute integrals over constant-sign pieces,
   # never abs(the total integral) when the function crosses the axis.
   zeros=s.solveset(f,X,domain=s.Interval(lo,hi)) if f!=0 else s.S.EmptySet
   if isinstance(zeros,s.FiniteSet) and len(zeros)<=100 or zeros==s.S.EmptySet:
    cuts=sorted(set([lo,hi]+list(zeros)),key=float);parts=[s.integrate(f,(X,l,u)) for l,u in zip(cuts,cuts[1:])]
    if all(not v.has(s.Integral) and v.is_finite is True for v in parts):area=str(s.simplify(sum(s.Abs(v) for v in parts)))
   if area is None:notes.append(tr('Nie ustalono dokładnego pola geometrycznego.','The exact geometric area could not be determined.'))
  elif primitive is not None and checked:result=str(primitive)+' + C'
  else:status='inconclusive'
 rows.append({'label':tr('Dziedzina oryginalnej funkcji','Domain of the original integrand'),'value':str(domain)})
 if mode=='definite':
  rows.append({'label':tr('Przedział całkowania, z orientacją','Integration bounds, with orientation'),'value':str(a)+' → '+str(b)})
  rows.append({'label':tr('Ciągłość na domkniętym przedziale','Continuity on the closed interval'),'value':tr('potwierdzona','confirmed') if proper else tr('niepotwierdzona','not confirmed')})
 if result is not None:rows.append({'label':tr('Wartość całki ze znakiem','Signed integral value') if mode=='definite' else tr('Funkcja pierwotna','Antiderivative'),'value':result})
 if area is not None:rows.append({'label':tr('Pole geometryczne, bez znaku','Geometric area, unsigned'),'value':area})
 if primitive is not None:
  rows.append({'label':tr('Pierwotna do sprawdzenia','Antiderivative for checking'),'value':str(primitive)+' + C'})
  rows.append({'label':tr('Kontrola F′(x) = f(x)','Check F′(x) = f(x)'),'value':tr('zgodna','confirmed') if checked else tr('nierozstrzygnięta','undecided')})
  if primitive_domain is not None:
   rows.append({'label':tr('Dziedzina rzeczywista pokazanej pierwotnej','Real domain of the displayed antiderivative'),'value':str(primitive_domain)})
   if domain.is_subset(primitive_domain) is not True:notes.append(tr('Pokazany wzór pierwotnej nie obejmuje całej rzeczywistej dziedziny funkcji. Inne składowe wymagają osobnej gałęzi lub zapisu; każda składowa ma własną stałą C.','The displayed antiderivative does not cover the whole real domain of the integrand. Other components need a separate branch or expression; each component has its own constant C.'))
  # Add the antiderivative curve, retaining its own real domain.
  fn=s.lambdify(X,primitive,modules='math');points=[]
  for p in next(c['points'] for c in study['curves'] if c['role']=='function'):
   x=p['x']
   try:
    y=float(fn(x));y=y if math.isfinite(y) and abs(y)<1e10 and p['y'] is not None and (primitive_domain is None or primitive_domain.contains(s.Rational(str(x)))==s.true) else None
   except (ValueError,TypeError,ZeroDivisionError,OverflowError):y=None
   points.append({'x':x,'y':y})
  study['curves'].append({'role':'primitive','label':'F(x), C = 0','points':points,'holes':[]})
 notes.append(tr('f(x) > 0 oznacza wzrost F; f(x) < 0 oznacza spadek F. Wykres nie dowodzi zbieżności całki.','f(x) > 0 means F increases; f(x) < 0 means F decreases. The graph does not prove integral convergence.'))
 return {'status':status,'integral_mode':mode,'rows':rows,'notes':notes,'result':result,'geometric_area':area,'derivative_check':checked,'bounds':[float(a),float(b)] if mode=='definite' else None,'analysis':study}
