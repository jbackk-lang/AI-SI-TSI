"""Elementary real-function analysis with exact domains and a bounded graph window."""
import ast,math
import sympy as s
from academic import expression,X
from sympy.calculus.util import continuous_domain

def normal(text):
 from math_notation import implicit
 for a,b in [('−','-'),('×','*'),('÷','/'),('²','**2'),('³','**3'),('^','**'),('π','pi'),('√','sqrt')]:text=text.replace(a,b)
 return implicit(text)[0]

def parsed(raw):
 text=normal(raw);value=expression(text);tree=ast.parse(text,mode='eval');domain=s.S.Reals
 for node in ast.walk(tree):
  if isinstance(node,ast.BinOp) and isinstance(node.op,ast.Div):
   denominator=expression(ast.unparse(node.right));zeros=s.solveset(denominator,X,domain=s.S.Reals)
   if zeros.has(s.ConditionSet):raise ValueError('Nie ustalono zer mianownika. / Denominator zeros could not be determined.')
   domain=domain-zeros
  if isinstance(node,ast.Call) or isinstance(node,ast.BinOp) and isinstance(node.op,(ast.Div,ast.Pow)):
   part=expression(ast.unparse(node));domain=s.Intersection(domain,continuous_domain(part,X,s.S.Reals))
  if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id in ('sin','cos','tan'):
   arg=expression(ast.unparse(node.args[0]))
   try:p=s.Poly(arg,X)
   except s.PolynomialError:raise ValueError('Trygonometria: argument a*x+b. / Trigonometry: argument a*x+b.')
   if p.degree()>1 or abs(p.coeff_monomial(X))>10:raise ValueError('Trygonometria: argument a*x+b, |a| ≤ 10. / Trigonometry: argument a*x+b, |a| ≤ 10.')
 return value,domain

def finite(values):
 if values==s.S.EmptySet:return []
 if isinstance(values,s.FiniteSet) and len(values)<=500:return sorted(list(values),key=lambda x:float(s.N(x)))
 return None

def bounded_set(domain,window):
 if domain==s.S.Reals:return window
 if isinstance(domain,s.Complement):return bounded_set(domain.args[0],window)-bounded_set(domain.args[1],window)
 if isinstance(domain,s.Union):return s.Union(*(bounded_set(a,window) for a in domain.args))
 if isinstance(domain,s.Intersection):return s.Intersection(*(bounded_set(a,window) for a in domain.args))
 if isinstance(domain,s.ImageSet) and domain.base_set==s.S.Integers:
  n=domain.lamda.variables[0];expr=domain.lamda.expr;a=s.diff(expr,n);b=expr.subs(n,0)
  if a.has(n) or a==0:raise NotImplementedError('Non-affine image set')
  ends=[float((v-b)/a) for v in (window.start,window.end)];lo=math.floor(min(ends))-2;hi=math.ceil(max(ends))+2
  if hi-lo>1000:raise ValueError('Zawęź przedział wykresu. / Narrow the plot interval.')
  return s.FiniteSet(*(expr.subs(n,k) for k in range(lo,hi+1) if window.contains(expr.subs(n,k))==s.true))
 return s.Intersection(domain,window)

def analyze(r):
 raw=r.get('expression','');lo,hi=float(r.get('x_min',-10)),float(r.get('x_max',10));en=r.get('language')=='en'
 def tr(pl,english):return english if en else pl
 if not isinstance(raw,str) or raw.count('=')>1:raise ValueError('Podaj jeden wzór lub równanie. / Enter one expression or equation.')
 if not math.isfinite(lo+hi) or lo>=hi or hi-lo>100 or max(abs(lo),abs(hi))>1000:raise ValueError('Dla funkcji elementarnych wybierz okno do 100 jednostek, pomiędzy -1000 i 1000. / For elementary functions choose a window up to 100 units between -1000 and 1000.')
 parts=raw.split('=');left,ld=parsed(parts[0]);right,rd=parsed(parts[1]) if len(parts)==2 else (s.S.Zero,s.S.Reals);domain=s.Intersection(ld,rd);f=s.simplify(left-right);derivative=s.diff(f,X);window=s.Interval(s.Rational(str(lo)),s.Rational(str(hi)));dw=bounded_set(domain,window);partial=[]
 if dw==s.S.EmptySet:raise ValueError('Brak dziedziny rzeczywistej w wybranym przedziale. / No real domain in the selected interval.')
 global_raw=s.solveset(f,X,domain=s.S.Reals) if f!=0 else domain
 global_finite=finite(global_raw)
 if global_finite is not None and all(domain.contains(v) in (s.true,s.false) for v in global_finite):global_roots=s.FiniteSet(*(v for v in global_finite if domain.contains(v)==s.true))
 else:global_roots=global_raw if domain==s.S.Reals or f==0 else s.Intersection(global_raw,domain,evaluate=False)

 rootset=s.solveset(f,X,domain=window) if f!=0 else dw;root_values=finite(rootset);rootset=s.FiniteSet(*(v for v in root_values if dw.contains(v)==s.true)) if root_values is not None else rootset;roots=[] if f==0 else finite(rootset)
 if roots is None:roots=[];partial.append(tr('Nie wyznaczono kompletu zer w oknie wykresu.','The complete zero set in the plot window could not be determined.'))
 try:dd=s.Intersection(dw,bounded_set(continuous_domain(derivative,X,s.S.Reals),window));critical=[] if derivative==0 or derivative.is_positive is True or derivative.is_negative is True else finite(s.solveset(derivative,X,domain=window));boundary=finite(s.Union(dw.boundary,dd.boundary))
 except (ValueError,NotImplementedError):dd=s.S.EmptySet;critical=None;boundary=finite(dw.boundary)
 if critical is None or boundary is None:partial.append(tr('Nie rozstrzygnięto pełnego przebiegu zmienności.','The full monotonicity analysis could not be decided.'))
 boundary=boundary or [];critical=critical or [];split=sorted(set([s.Rational(str(lo)),s.Rational(str(hi))]+boundary+critical),key=lambda x:float(s.N(x)));monotonic=[];segments=[]
 if not partial:
  for a,b in zip(split,split[1:]):
   interval=s.Interval.open(a,b)
   if interval.is_subset(dd) is not True:continue
   sign=s.sign(derivative.subs(X,(a+b)/2))
   if sign not in (-1,0,1):partial.append(tr('Nie rozstrzygnięto znaku pochodnej na części przedziału.','The derivative sign could not be decided on part of the interval.'));continue
   segments.append((a,b,int(sign)));monotonic.append({'interval':'('+str(a)+', '+str(b)+')','bounds':[float(a),float(b)],'direction':tr('rośnie','increasing') if sign>0 else tr('maleje','decreasing') if sign<0 else tr('stała','constant')})
 try:original_boundary=finite(domain.boundary) or []
 except NotImplementedError:original_boundary=[]
 critical=[v for v in critical if dd.contains(v)==s.true]
 extrema=[]
 for c in sorted(set(critical+boundary),key=lambda x:float(s.N(x))):
  if dw.contains(c)!=s.true:continue
  prev=next((sign for a,b,sign in segments if b==c),None);after=next((sign for a,b,sign in segments if a==c),None);kind='minimum' if prev==-1 and after==1 else 'maximum' if prev==1 and after==-1 else None
  # A true included boundary of the original domain may be a one-sided extremum.
  if kind is None and c in original_boundary:kind='minimum' if prev is None and after==1 or after is None and prev==-1 else 'maximum' if prev is None and after==-1 or after is None and prev==1 else None
  if kind and f.subs(X,c).is_finite is True:extrema.append({'x':str(c),'y':str(f.subs(X,c)),'plot_x':float(c),'plot_y':float(f.subs(X,c)),'kind':kind})
 discontinuities=[]
 for c in boundary:
  if dw.contains(c)==s.true:continue
  limits=[]
  for direction in ('-','+'):
   neighbors=[v for v in split if v<c] if direction=='-' else [v for v in split if v>c]
   neighbor=(max(neighbors) if direction=='-' else min(neighbors)) if neighbors else None
   allowed=neighbor is not None and s.Interval.open(min(c,neighbor),max(c,neighbor)).is_subset(dw) is True
   limits.append(s.limit(f,X,c,dir=direction) if allowed else None)
  m,p=limits;hole=m is not None and m==p and m.is_finite is True;pole=any(v in (s.oo,-s.oo) for v in limits)
  if hole or pole:discontinuities.append({'x':str(c),'position':float(c),'kind':'hole' if hole else 'pole','left':str(m) if m is not None else tr('poza dziedziną','outside domain'),'right':str(p) if p is not None else tr('poza dziedziną','outside domain'),'y':float(m) if hole else None})
 infinity=[]
 for endpoint in (-s.oo,s.oo):
  try:
   if domain.has(s.ImageSet):
    if f.has(s.tan):continue
   elif (domain.inf if endpoint==-s.oo else domain.sup)!=endpoint:continue
   limit=s.limit(f,X,endpoint);infinity.append((endpoint,limit))
  except (ValueError,NotImplementedError):pass
 hs=set(v for _,v in infinity if v.is_finite is True and not v.has(s.AccumBounds,s.Limit));asymptote=str(next(iter(hs))) if len(hs)==1 else None
 sign_intervals=[];zs=finite(rootset)
 if zs is not None or f==0:
  bounds=sorted(set([s.Rational(str(lo)),s.Rational(str(hi))]+boundary+(zs or [])),key=lambda x:float(s.N(x)))
  for a,b in zip(bounds,bounds[1:]):
   if s.Interval.open(a,b).is_subset(dw) is not True:continue
   sign=s.sign(f.subs(X,(a+b)/2))
   if sign in (-1,0,1):sign_intervals.append({'interval':'('+str(a)+', '+str(b)+')','bounds':[float(a),float(b)],'sign':int(sign)})
 curves=[];definitions=[('f(x) = '+str(f),f,'function')]
 if len(parts)==2:definitions=[(tr('Lewa strona','Left side')+' = '+str(left),left,'left'),(tr('Prawa strona','Right side')+' = '+str(right),right,'right')]+definitions
 if asymptote is not None:definitions.append(('y = '+asymptote,s.sympify(asymptote),'asymptote'))
 definitions.append(('f′(x) = '+str(derivative),derivative,'derivative'));breaks=[float(c) for c in boundary if dw.contains(c)!=s.true];xs=sorted(set([lo+(hi-lo)*i/400 for i in range(401)]+[float(c) for c in boundary]+[float(c) for c in roots]))
 components=list(dw.args) if isinstance(dw,s.Union) else [dw]
 numeric_intervals=[(float(v.start),float(v.end),v.left_open,v.right_open) for v in components if isinstance(v,s.Interval)]
 numeric_points=[float(x) for v in components if isinstance(v,s.FiniteSet) for x in v]
 def in_plot_domain(x):
  if len(numeric_intervals)+sum(isinstance(v,s.FiniteSet) for v in components)!=len(components):return dw.contains(s.Rational(str(x)))==s.true
  return any((x>a if left_open else x>=a) and (x<b if right_open else x<=b) for a,b,left_open,right_open in numeric_intervals) or x in numeric_points
 for label,e,role in definitions:
  fn=s.lambdify(X,e,modules='math');points=[]
  for x in xs:
   try:
    y=float(fn(x));y=y if math.isfinite(y) and abs(y)<1e10 and in_plot_domain(x) and not any(abs(x-v)<1e-12 for v in breaks) else None
   except (ValueError,TypeError,ZeroDivisionError,OverflowError):y=None
   points.append({'x':x,'y':y})
  curves.append({'label':label,'role':role,'points':points,'holes':[{'x':d['position'],'y':d['y']} for d in discontinuities if d['kind']=='hole' and role=='function']})
 rows=[{'label':tr('Badana funkcja','Studied function'),'value':'f(x) = '+str(f)},{'label':tr('Dziedzina oryginalnego zapisu','Domain of original expression'),'value':str(domain)},{'label':tr('Zbiór rozwiązań w całej dziedzinie','Solution set over the whole domain'),'value':str(global_roots)},{'label':tr('Pochodna','Derivative'),'value':str(derivative)}]
 rows.extend({'label':tr('Granica dla x → ','Limit as x → ')+str(a),'value':(tr('Nie istnieje — oscylacje w zakresie ','Does not exist — oscillations within ')+str(b)) if isinstance(b,s.AccumBounds) else str(b)} for a,b in infinity)
 notes=[tr('Kąty we wzorach sin, cos i tan są w radianach.','Angles in sin, cos and tan expressions are in radians.'),tr('Przedziały znaku, monotoniczność i widoczne zera dotyczą wybranego okna wykresu. Dziedzina i zbiór rozwiązań są podane osobno dla całej osi.','Sign intervals, monotonicity and visible zeros refer to the selected plot window. The domain and solution set are listed separately for the whole real line.')]+partial
 learned=None
 if r.get('learned_signal') is True:
  pts=next(c['points'] for c in curves if c['role']=='function');values=[p['y'] for p in pts[::2]]
  if len(values)<=256 and all(v is not None for v in values):
   from pathlib import Path
   import sys,torch
   torch.set_num_threads(1);native=Path(__file__).resolve().parents[1]/'tsi_universal';sys.path.insert(0,str(native));from signal_analysis import SignalAnalysis
   learned=SignalAnalysis(native).analyze(values)
  else:learned={'state':'unresolved','patterns':[]}
 return {'status':'partial' if partial else 'ok','method':'elementary_function_study','expression':raw,'function':str(f),'domain':str(domain),'solution_set':str(global_roots),'exact_roots':list(map(str,finite(global_roots))) if finite(global_roots) is not None else None,'roots':list(map(str,roots)),'root_points':[float(v) for v in roots],'checks':[{'x':str(v),'verified':s.simplify(f.subs(X,v))==0} for v in roots],'rows':rows,'monotonic':monotonic,'extrema':extrema,'discontinuities':discontinuities,'asymptote':asymptote,'curves':curves,'notes':notes,'sign_intervals':sign_intervals,'learned_signal':learned,'scope':tr('Funkcje elementarne: dokładna dziedzina i obliczenia symboliczne; wykres to podgląd numeryczny. Nierozstrzygnięte własności są wskazane.','Elementary functions: exact domain and symbolic calculations; the plot is a numerical preview. Undecided properties are identified.')}
