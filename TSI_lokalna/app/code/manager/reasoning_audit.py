"""Bounded exact audit: real univariate equations and identity counterexamples."""
import ast
import hashlib
from pathlib import Path
import sympy as s
from sympy.calculus.util import continuous_domain
from input_validation import math_input

X=s.Symbol('x',real=True)
DOMAINS={'integers':s.S.Integers,'positive_integers':s.Intersection(s.S.Integers,s.Interval.open(0,s.oo)),'real':s.S.Reals,'positive':s.Interval.open(0,s.oo),'nonnegative':s.Interval(0,s.oo),'nonzero':s.S.Reals-s.FiniteSet(0)}
SAMPLES=[s.Integer(v) for v in (0,1,-1,2,-2,3,-3,4,-4,10,-10)]+[s.Rational(1,2),s.Rational(-1,2)]

def parsed(text):
    """Retain domains of original operations even after symbolic cancellation."""
    math_input(text)
    text=text.replace('²','**2').replace('³','**3').replace('^','**').replace('−','-').replace('×','*').replace('÷','/').replace('π','pi')
    tree=ast.parse(text.strip(),mode='eval')
    if len(list(ast.walk(tree)))>60:raise ValueError('Wyrażenie jest za złożone; uprość zapis kroku.')
    domain=s.S.Reals
    def restrict(expr):
        nonlocal domain
        try:domain=s.Intersection(domain,continuous_domain(expr,X,s.S.Reals))
        except (NotImplementedError,ValueError):raise ValueError('Nie udało się ustalić dziedziny tego zapisu.')
    def visit(n):
        nonlocal domain
        if isinstance(n,ast.Constant) and type(n.value) in (int,float) and len(str(n.value))<=12:return s.Rational(str(n.value))
        if isinstance(n,ast.Name) and n.id in ('x','pi','E'):return {'x':X,'pi':s.pi,'E':s.E}[n.id]
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd)):
            a=visit(n.operand);return -a if isinstance(n.op,ast.USub) else a
        if isinstance(n,ast.BinOp):
            a,b=visit(n.left),visit(n.right)
            if isinstance(n.op,ast.Add):return a+b
            if isinstance(n.op,ast.Sub):return a-b
            if isinstance(n.op,ast.Mult):return a*b
            if isinstance(n.op,ast.Div):
                if b==0:raise ValueError('Dzielenie przez zero w kroku.')
                if not b.is_rational_function(X):raise ValueError('Mianownik musi być funkcją wymierną zmiennej x.')
                zeros=s.solveset(b,X,domain=s.S.Reals)
                if zeros.has(s.ConditionSet):raise ValueError('Nie ustalono miejsc zerowych mianownika.')
                domain=domain-zeros
                return a/b
            if isinstance(n.op,ast.Pow) and b.is_number and abs(b)<=12:
                value=s.Pow(a,b,evaluate=False);restrict(value);return a**b
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in ('sqrt','Abs','sin','cos','exp','log') and len(n.args)==1 and not n.keywords:
            a=visit(n.args[0]);fn=getattr(s,n.func.id);value=fn(a,evaluate=False);restrict(value);return fn(a)
        raise ValueError('Obsługiwane: x, liczby, działania, potęgi do 12, sqrt, Abs, sin, cos, exp, log.')
    value=visit(tree.body)
    if value.has(s.zoo,s.nan,s.oo,-s.oo):raise ValueError('Krok zawiera nieokreślone lub nieskończone wyrażenie.')
    return value,domain

def equation(text,domain):
    if not isinstance(text,str) or len(text)>220 or text.count('=')!=1:raise ValueError('Każdy krok musi zawierać jedno równanie, np. x*(x-1)=0; limit 220 znaków.')
    left,right=text.split('=');a,da=parsed(left);b,db=parsed(right)
    allowed=s.Intersection(domain,da,db);difference=s.cancel(a-b)
    solutions=None
    if allowed==s.S.EmptySet:solutions=s.S.EmptySet
    elif difference==0:solutions=allowed
    elif difference.is_rational_function(X):
        numerator=s.fraction(difference)[0]
        if s.Poly(numerator,X).degree()<=6:
            solutions=s.solveset(numerator,X,domain=allowed)
            if solutions.has(s.ConditionSet):solutions=None
    return {'text':text,'left':a,'right':b,'domain':allowed,'difference':difference,'solutions':solutions}

def member(values,x):
    if values is None:return None
    result=values.contains(x)
    return True if result==s.true else False if result==s.false else None

def satisfies(eq,x):
    if member(eq['domain'],x) is not True:return None
    value=s.simplify(eq['difference'].subs(X,x))
    if value==0:return True
    if value.is_zero is False:return False
    return None

def witness(before,after,lost=None,gained=None):
    samples=list(SAMPLES)
    for values in (lost,gained):
        if isinstance(values,s.FiniteSet):samples=list(values)+samples
    for x in samples:
        a,b=satisfies(before,x),satisfies(after,x)
        # Undefined is not falsely labelled false; solutions removed by domain still matter.
        sa=member(before['solutions'],x) if before['solutions'] is not None else a
        sb=member(after['solutions'],x) if after['solutions'] is not None else b
        if (sa is True and (sb is False or member(after['domain'],x) is False)) or (sb is True and (sa is False or member(before['domain'],x) is False)):
            return {'x':str(x),'before':'nieokreślone' if a is None else 'prawda' if a else 'fałsz','after':'nieokreślone' if b is None else 'prawda' if b else 'fałsz'}
    return None

def audit(r):
    mode=r.get('mode','steps');domain_name=r.get('domain','real')
    if domain_name not in DOMAINS:raise ValueError('Nieznana dziedzina.')
    domain=DOMAINS[domain_name]
    text=r.get('steps','')
    if not isinstance(text,str) or len(text)>2200:raise ValueError('Limit zapisu: 2200 znaków.')
    lines=[line.strip() for line in text.splitlines() if line.strip()]
    if mode not in ('steps','identity'):raise ValueError('Nieznany tryb audytu.')
    if mode=='identity' and len(lines)!=1:raise ValueError(f'Tryb tożsamości wymaga jednej równości. Wpisano wierszy: {len(lines)}. Dla kilku kolejnych równań wybierz równoważność kolejnych równań.')
    if mode=='steps' and not 2<=len(lines)<=10:raise ValueError(f'Porównanie kroków wymaga 2–10 równań. Wpisano wierszy: {len(lines)}. Dla jednej równości wybierz tryb tożsamości.')
    equations=[]
    for i,line in enumerate(lines):
        try:equations.append(equation(line,domain))
        except ValueError as error:raise ValueError(f'Wiersz {i+1}: {error}')
    records=[]
    if mode=='identity':
        eq=equations[0];counter=None
        for x in SAMPLES:
            if satisfies(eq,x) is False:
                counter={'x':str(x),'left':str(s.simplify(eq['left'].subs(X,x))),'right':str(s.simplify(eq['right'].subs(X,x)))};break
        refined=s.simplify(s.refine(eq['difference'],s.Q.positive(X) if domain_name=='positive' else s.Q.nonnegative(X) if domain_name=='nonnegative' else True))
        status='refuted' if counter else 'confirmed' if refined==0 and (domain-eq['domain'])==s.S.EmptySet else 'unknown'
        records=[{'step':1,'status':status,'counterexample':counter,'reason':'Znaleziono kontrprzykład.' if counter else 'Różnica stron jest dokładnie zerem na całej zadanej dziedzinie.' if status=='confirmed' else 'Nie potwierdzono tożsamości w całej zadanej dziedzinie; brak kontrprzykładu w próbce nie jest dowodem.','domain':str(eq['domain'])}]
    else:
        for i,(before,after) in enumerate(zip(equations,equations[1:]),2):
            a,b=before['solutions'],after['solutions'];lost=gained=None
            if a is not None and b is not None:
                lost=a-b;gained=b-a
                empty_lost=lost==s.S.EmptySet;empty_gained=gained==s.S.EmptySet
                status='confirmed' if empty_lost and empty_gained else 'refuted' if lost.is_empty is False or gained.is_empty is False else 'unknown'
            else:status='unknown'
            counter=witness(before,after,lost,gained)
            if counter:status='refuted'
            reason='Zbiory rozwiązań obu równań są dokładnie równe.' if status=='confirmed' else 'Nie ustalono równoważności. Ten zakres obejmuje dokładne rozwiązywanie równań wymiernych stopnia do 6; próbki nie dowodzą równoważności.'
            if status=='refuted':reason='Przejście zmienia zbiór rozwiązań: traci rozwiązania lub wprowadza nowe.'
            records.append({'step':i,'from':before['text'],'to':after['text'],'status':status,'reason':reason,
                'lost_solutions':str(lost) if lost is not None else None,'introduced_solutions':str(gained) if gained is not None else None,
                'domain_before':str(before['domain']),'domain_after':str(after['domain']),'counterexample':counter,
                'hint':'Sprawdź dzielenie lub skracanie przez wyrażenie mogące być zerem, potęgowanie i zachowanie dziedziny.' if status=='refuted' else None})
    status='refuted' if any(v['status']=='refuted' for v in records) else 'unknown' if any(v['status']=='unknown' for v in records) else 'confirmed'
    return {'task':'audit','status':status,'records':records,'first_invalid_step':next((v['step'] for v in records if v['status']=='refuted'),None),
        'domain':str(domain),'equations':[{'text':e['text'],'domain':str(e['domain']),'solutions':str(e['solutions']) if e['solutions'] is not None else 'nierozstrzygnięte'} for e in equations],
        'scope':'Deterministyczny audyt SymPy, bez nowego treningu TSI. Porównuje sąsiednie równania; nie ocenia prawdziwości założeń treści ani poprawności dowolnego dowodu. Pusta dziedzina nie potwierdza tożsamości.',
        'learned_inference':False,'engine_version':s.__version__,'audit_version':1,
        'audit_source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
