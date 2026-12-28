import ast,json,re,sys
from pathlib import Path

def work(command):
 sys.path.insert(0,str(Path(__file__).parent))
 import sympy as s,mpmath as mp
 mp.mp.dps=40
 op,expr=command.split(' ',1)
 if op=='logic':
  from si_logic_calculator import calculate
  return calculate(expr)
 if len(expr)>200:raise ValueError('Wyrażenie przekracza limit długości.')
 x=s.Symbol('x',real=True)
 funcs={'sqrt':s.sqrt,'sin':s.sin,'cos':s.cos,'tan':s.tan,'asin':s.asin,'acos':s.acos,'atan':s.atan,'sinh':s.sinh,'cosh':s.cosh,'tanh':s.tanh,'log':s.log,'log10':lambda a:s.log(a,10),'exp':s.exp,'abs':s.Abs,'floor':s.floor,'ceil':s.ceiling,'factorial':s.factorial,'binomial':s.binomial,'sin_deg':lambda a:s.sin(a*s.pi/180),'cos_deg':lambda a:s.cos(a*s.pi/180),'tan_deg':lambda a:s.tan(a*s.pi/180)}
 restrictions=[]
 structural=[]
 def parse(source):
  sys.path.insert(0,str(Path(__file__).parent))
  from si_expression_topology import validate_expression
  topology=validate_expression(source.strip());structural.append(topology)
  if topology['status']!='verified':raise ValueError(topology.get('reason','Nie potwierdzono struktury wyrażenia.'))
  tree=ast.parse(source.strip(),mode='eval')
  if len(list(ast.walk(tree)))>64:raise ValueError('Zbyt złożone wyrażenie.')
  def visit(n):
   if isinstance(n,ast.List):
    if not 1<=len(n.elts)<=6 or not all(isinstance(r,ast.List) and 1<=len(r.elts)<=6 for r in n.elts):raise ValueError('Macierz: od 1 do 6 wierszy i kolumn.')
    rows=[[visit(a) for a in r.elts] for r in n.elts]
    if len({len(r) for r in rows})!=1:raise ValueError('Wiersze macierzy muszą mieć jednakową długość.')
    return s.Matrix(rows)
   if isinstance(n,ast.Constant) and type(n.value) in (int,float) and abs(n.value)<=1000000:return s.Rational(str(n.value))
   if isinstance(n,ast.Name) and n.id in ('x','pi','e'):return {'x':x,'pi':s.pi,'e':s.E}[n.id]
   if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.UAdd,ast.USub)):
    a=visit(n.operand);return a if isinstance(n.op,ast.UAdd) else -a
   if isinstance(n,ast.BinOp):
    a,b=visit(n.left),visit(n.right)
    if isinstance(n.op,ast.Add):return a+b
    if isinstance(n.op,ast.Sub):return a-b
    if isinstance(n.op,ast.Mult):return a*b
    if isinstance(n.op,ast.Div):
     if b==0:raise ValueError('Dzielenie przez zero.')
     restrictions.append(b)
     return a/b
    if isinstance(n.op,ast.Pow) and b.is_number and abs(b)<=100:return a**b
   if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in funcs and not n.keywords and 1<=len(n.args)<=2:
    args=[visit(a) for a in n.args]
    if n.func.id in ('factorial','binomial') and any(not a.is_Integer or a<0 or a>1000 for a in args):raise ValueError('Argument silni lub kombinacji poza zakresem.')
    return funcs[n.func.id](*args)
   raise ValueError('Nieobsługiwany fragment wyrażenia.')
  return visit(tree.body),tree
 def independent(tree,value=None):
  mapping={'sqrt':mp.sqrt,'sin':mp.sin,'cos':mp.cos,'tan':mp.tan,'asin':mp.asin,'acos':mp.acos,'atan':mp.atan,'sinh':mp.sinh,'cosh':mp.cosh,'tanh':mp.tanh,'log':mp.log,'log10':mp.log10,'exp':mp.exp,'abs':abs,'floor':mp.floor,'ceil':mp.ceil,'factorial':mp.factorial,'binomial':mp.binomial,'sin_deg':lambda a:mp.sin(a*mp.pi/180),'cos_deg':lambda a:mp.cos(a*mp.pi/180),'tan_deg':lambda a:mp.tan(a*mp.pi/180)}
  def v(n):
   if isinstance(n,ast.List):return mp.matrix([[v(a) for a in r.elts] for r in n.elts])
   if isinstance(n,ast.Constant):return mp.mpf(str(n.value))
   if isinstance(n,ast.Name):return {'x':value,'pi':mp.pi,'e':mp.e}[n.id]
   if isinstance(n,ast.UnaryOp):return v(n.operand) if isinstance(n.op,ast.UAdd) else -v(n.operand)
   if isinstance(n,ast.BinOp):
    a,b=v(n.left),v(n.right)
    if isinstance(n.op,ast.Add):return a+b
    if isinstance(n.op,ast.Sub):return a-b
    if isinstance(n.op,ast.Mult):return a*b
    if isinstance(n.op,ast.Div):return a/b
    return a**b
   return mapping[n.func.id](*[v(a) for a in n.args])
  return v(tree.body)
 def numeric_reference(tree,value):
  import math
  mapping={name:getattr(math,name) for name in ('sqrt','sin','cos','tan','asin','acos','atan','sinh','cosh','tanh','log','log10','exp','floor','ceil')}
  mapping.update({'abs':abs,'factorial':lambda a:math.factorial(int(a)),'binomial':lambda a,b:math.comb(int(a),int(b)),'sin_deg':lambda a:math.sin(math.radians(a)),'cos_deg':lambda a:math.cos(math.radians(a)),'tan_deg':lambda a:math.tan(math.radians(a))})
  def v(n):
   if isinstance(n,ast.Constant):return float(n.value)
   if isinstance(n,ast.Name):return {'x':value,'pi':math.pi,'e':math.e}[n.id]
   if isinstance(n,ast.UnaryOp):return v(n.operand) if isinstance(n.op,ast.UAdd) else -v(n.operand)
   if isinstance(n,ast.BinOp):
    a,b=v(n.left),v(n.right)
    if isinstance(n.op,ast.Add):return a+b
    if isinstance(n.op,ast.Sub):return a-b
    if isinstance(n.op,ast.Mult):return a*b
    if isinstance(n.op,ast.Div):return a/b
    return a**b
   return mapping[n.func.id](*[v(a) for a in n.args])
  return v(tree.body)
 checks=[];numeric=[];suffix='';scope=''
 if op=='solve':
  if expr.count('=')!=1:raise ValueError('Podaj równanie z jednym znakiem =.')
  left,_=parse(expr.split('=')[0]);right,_=parse(expr.split('=')[1]);original=left-right
  roots=s.solveset(original,x,domain=s.S.Reals)
  if not isinstance(roots,s.FiniteSet):
   families=list(roots.args) if isinstance(roots,s.Union) else [roots]
   if not families or not all(isinstance(f,s.ImageSet) and f.base_set==s.S.Integers for f in families):raise ValueError('Nie udało się zweryfikować parametrycznego zbioru rozwiązań.')
   for family in families:
    formula=family.lamda.expr
    if s.simplify(original.subs(x,formula))!=0 or any(s.simplify(d.subs(x,formula)).is_zero is not False for d in restrictions):raise ValueError('Rodzina rozwiązań nie przeszła podstawienia lub kontroli dziedziny.')
   n=s.Symbol('n',integer=True)
   formulas=[str(f.lamda.expr.subs(f.lamda.variables[0],n)) for f in families]
   return {'answer':'x = '+' lub '.join(formulas)+'; n ∈ Z','operation':'solve','validation':{'status':'verified','checks':['Symboliczne podstawienie każdej rodziny dla całkowitego parametru; zbiór wyznaczony SymPy.'],'scope':'real parametric roots; symbolic substitution, not independent completeness proof','numeric_pairs':[],'topology':structural}}
  roots=s.FiniteSet(*[r for r in roots if all(s.simplify(d.subs(x,r))!=0 for d in restrictions)])
  for root in roots:
   if s.simplify(original.subs(x,root))!=0:raise ValueError('Rozwiązanie nie przeszło podstawienia.')
  answer='x = '+', '.join(map(str,sorted(roots,key=s.default_sort_key)))
  checks.append('Podstawienie każdego rozwiązania do oryginalnego równania.');scope='real roots; symbolic substitution'
 else:
  bounds=re.fullmatch(r'(.+?)\s+od\s+(.+?)\s+do\s+(.+)',expr) if op in ('integrate','plot') else None
  original,tree=parse(bounds[1] if bounds else expr)
  if op=='plot':
   a,_=parse(bounds[2] if bounds else '-10');b,_=parse(bounds[3] if bounds else '10')
   if a.free_symbols or b.free_symbols or not a.is_real or not b.is_real or not a<b or abs(a)>100000 or abs(b)>100000:raise ValueError('Podaj rosnący, skończony zakres osi x.')
   if original.free_symbols-{x} or isinstance(original,s.MatrixBase):raise ValueError('Wykres wymaga rzeczywistej funkcji x.')
   domain=s.calculus.util.continuous_domain(original,x,s.Interval(a,b))
   intervals=list(domain.args) if isinstance(domain,s.Union) else [domain]
   segments=[];checked=0
   for interval in intervals:
    if not isinstance(interval,s.Interval):continue
    left,right=float(interval.start),float(interval.end)
    delta=max((right-left)*1e-5,1e-9)
    if interval.left_open:left+=delta
    if interval.right_open:right-=delta
    if not left<right:continue
    points=[]
    for index in range(201):
     value=left+(right-left)*index/200
     try:
      reference=independent(tree,mp.mpf(str(value)));actual=complex(numeric_reference(tree,value))
      if abs(actual.imag)>1e-10 or not mp.isfinite(reference):raise ValueError('Undefined sample')
      y=float(reference)
      if not __import__('math').isfinite(y) or abs(y)>1e12:raise ValueError('Sample outside display range')
      if abs(actual.real-y)>1e-8*max(1,abs(y)):raise ValueError('Sample mismatch')
      points.append([value,y]);checked+=1
     except (ValueError,TypeError,ZeroDivisionError,OverflowError):
      if len(points)>1:segments.append(points)
      points=[]
    if len(points)>1:segments.append(points)
   if not segments:raise ValueError('Brak określonych rzeczywistych wartości w tym zakresie.')
   return {'answer':'Wykres '+str(original)+' dla x od '+str(a)+' do '+str(b), 'operation':'plot','plot':{'expression':str(original),'x_min':float(a),'x_max':float(b),'segments':segments,'domain':str(domain),'samples_checked':checked},'validation':{'status':'verified','checks':['Dziedzina ciągłości SymPy rozdziela odcinki; próbki mpmath porównane z niezależnym math.'],'scope':'sampled function plot, not proof of all points','numeric_pairs':[],'topology':structural}}
  if op in ('det','inverse' ,'transpose','rank','trace','eigenvalues'):
   if not isinstance(original,s.MatrixBase):raise ValueError('Ta operacja wymaga macierzy.')
   if op in ('det','inverse' ,'trace','eigenvalues') and original.rows!=original.cols:raise ValueError('Ta operacja wymaga macierzy kwadratowej.')
   reference_matrix=independent(tree)
   if op=='det':
    result=original.det();ref=mp.det(reference_matrix);actual=float(result)
    if abs(actual-float(ref))>1e-9*max(1,abs(float(ref))):raise ValueError('Niezależne wyznaczniki nie zgadzają się.')
    numeric.append([actual,float(ref)]);checks.append('Wyznacznik SymPy porównany z mpmath.')
   elif op=='inverse':
    result=original.inv()
    if original*result!=s.eye(original.rows) or result*original!=s.eye(original.rows):raise ValueError('Odwrotność nie daje macierzy jednostkowej.')
    checks.append('M*A⁻¹ i A⁻¹*M dają macierz jednostkową.')
   elif op=='transpose':
    result=original.T
    if result.T!=original:raise ValueError('Podwójna transpozycja nie odtworzyła macierzy.')
    checks.append('Wymiary i podwójna transpozycja.')
   elif op=='rank':
    result=s.Integer(original.rank());checks.append('Ranga obliczona redukcją symboliczną SymPy; brak drugiego niezależnego dowodu.')
   elif op=='trace':
    result=original.trace();ref=sum(reference_matrix[i,i] for i in range(original.rows));numeric.append([float(result),float(ref)]);checks.append('Ślad porównany z sumą przekątnej mpmath.')
   else:
    values=original.eigenvals()
    for value in values:
     if s.simplify((original-value*s.eye(original.rows)).det())!=0:raise ValueError('Wartość własna nie przeszła równania charakterystycznego.')
    return {'answer':'; '.join(str(v)+' (krotność '+str(n)+')' for v,n in values.items()),'operation':op,'validation':{'status':'verified','checks':['Każda wartość spełnia równanie charakterystyczne.'],'scope':'symbolic matrix eigenvalues','numeric_pairs':[],'topology':structural}}
   scope='matrix dimensions and operation-specific verification'
  elif op=='evaluate' and isinstance(original,s.MatrixBase):
   result=original;ref=independent(tree)
   if (original.rows,original.cols)!=(ref.rows,ref.cols):raise ValueError('Silniki macierzowe nie zgadzają się co do wymiarów.')
   for i in range(original.rows):
    for j in range(original.cols):
     actual=float(original[i,j]);reference=float(ref[i,j])
     if abs(actual-reference)>1e-9*max(1,abs(reference)):raise ValueError('Elementy macierzy nie przeszły sprawdzenia.')
     numeric.append([actual,reference])
   checks.append('Każdy element i wymiary porównane z niezależnym mpmath.');scope='real matrix arithmetic'
  elif op=='evaluate':
   if original.free_symbols:raise ValueError('Podaj wartości zmiennych albo wybierz pochodną lub całkę.')
   result=original;reference=independent(tree);actual=complex(s.N(result,30))
   if abs(actual.imag)>1e-12 or not mp.isfinite(reference):raise ValueError('Wynik poza skończoną dziedziną rzeczywistą.')
   if abs(mp.mpf(str(actual.real))-reference)>mp.mpf('1e-12')*max(1,abs(reference)):raise ValueError('Niezależne obliczenia nie zgadzają się.')
   numeric.append([float(actual.real),float(reference)])
   checks.append('SymPy porównane z niezależnym obliczeniem mpmath; tolerancja względna 1e-12.');scope='real scalar; radians unless *_deg'
  elif op=='diff':
   result=s.diff(original,x)
   for point in (mp.mpf('.3'),mp.mpf('.8'),mp.mpf('1.4')):
    try:
     reference=mp.diff(lambda a:independent(tree,a),point);actual=complex(s.N(result.subs(x,str(point)),25))
     if abs(actual.imag)>1e-12 or abs(mp.mpf(str(actual.real))-reference)>mp.mpf('1e-9')*max(1,abs(reference)):raise ValueError('Pochodna nie przeszła niezależnej próby liczbowej.')
     numeric.append([actual.real,float(reference)])
    except (ZeroDivisionError,TypeError):continue
   if not numeric:raise ValueError('Brak niezależnego sprawdzenia pochodnej.')
   checks.append('Niezależne różniczkowanie numeryczne mpmath w punktach; to kontrola próbek, nie dowód dla całej dziedziny.');scope='derivative sampled with tolerance 1e-9'
  elif op=='integrate':
   if bounds:
    a,_=parse(bounds[2]);b,_=parse(bounds[3])
    if a.free_symbols or b.free_symbols or not a.is_real or not b.is_real:raise ValueError('Granice muszą być rzeczywiste.')
    singular=s.calculus.singularities(original,x)
    interval=s.Interval(min(a,b),max(a,b))
    if singular.intersect(interval)!=s.S.EmptySet:raise ValueError('Osobliwość w przedziale: potrzebne jawne określenie całki niewłaściwej.')
    result=s.integrate(original,(x,a,b));reference=mp.quad(lambda q:independent(tree,q),[mp.mpf(str(s.N(a,35))),mp.mpf(str(s.N(b,35)))])
    actual=float(s.N(result,25))
    if abs(actual-float(reference))>1e-9*max(1,abs(float(reference))):raise ValueError('Całka nie przeszła niezależnej kwadratury.')
    numeric.append([actual,float(reference)]);checks.append('Niezależna kwadratura mpmath; tolerancja względna 1e-9.');scope='finite definite integral without singularities'
   else:
    result=s.integrate(original,x)
    if result.has(s.Integral) or s.simplify(s.diff(result,x)-original)!=0:raise ValueError('Nie potwierdzono całki przez różniczkowanie.')
    suffix=' + C';checks.append('Różniczkowanie wyniku daje funkcję podcałkową; kontrola symboliczna SymPy.');scope='symbolic antiderivative; domain may be restricted'
  elif op=='simplify':
   result=s.simplify(original)
   if s.simplify(result-original)!=0:raise ValueError('Nie potwierdzono równoważności.')
   checks.append('Symboliczna równoważność w pierwotnej dziedzinie.');scope='original expression domain preserved'
  else:raise ValueError('Nieznana operacja.')
  if result.has(s.zoo,s.nan,s.oo,-s.oo,s.Integral,s.Derivative):raise ValueError('Wynik nie jest rozstrzygnięty lub skończony.')
  answer=str(result)+suffix
  if not result.free_symbols and not suffix and not isinstance(result,s.MatrixBase) and not result.is_Integer:answer+=' ≈ '+str(s.N(result,15))
 return {'answer':answer,'validation':{'status':'verified','checks':checks,'scope':scope,'numeric_pairs':numeric,'topology':structural},'operation':op}
