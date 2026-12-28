"""Exact academic tools. No learned inference or arbitrary Python evaluation."""
import ast
import itertools
import re
import math
import sympy as s

X=s.Symbol('x', real=True)
FUNCTIONS={k:getattr(s,k) for k in ('sin','cos','tan','exp','log','sqrt','Abs')}

def expression(text,extra_symbols=None):
    if not isinstance(text,str) or not 0<len(text)<=180: raise ValueError('Wyrażenie: od 1 do 180 znaków.')
    tree=ast.parse(text.replace('^','**').replace('π','pi').replace('ℯ','e').replace('𝑒','e'),mode='eval')
    if sum(1 for _ in ast.walk(tree))>65: raise ValueError('Za złożone wyrażenie.')
    def visit(n,depth=0):
        if depth>14: raise ValueError('Za głębokie wyrażenie.')
        if isinstance(n,ast.Constant) and type(n.value) in (int,float):
            if len(str(n.value))>12: raise ValueError('Za duża liczba.')
            return s.Rational(str(n.value))
        if isinstance(n,ast.Name) and extra_symbols and n.id in extra_symbols:return extra_symbols[n.id]
        if isinstance(n,ast.Name) and n.id in ('x','pi','E','e'): return {'x':X,'pi':s.pi,'E':s.E,'e':s.E}[n.id]
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd)):
            v=visit(n.operand,depth+1);return -v if isinstance(n.op,ast.USub) else v
        if isinstance(n,ast.BinOp):
            a,b=visit(n.left,depth+1),visit(n.right,depth+1)
            if isinstance(n.op,ast.Pow):
                if a==s.E and b.is_number is not True:return s.exp(b)
                if b.is_number is not True or abs(b)>12: raise ValueError('Potęga musi być liczbą od -12 do 12.')
                return a**b
            if isinstance(n.op,ast.Add): return a+b
            if isinstance(n.op,ast.Sub): return a-b
            if isinstance(n.op,ast.Mult): return a*b
            if isinstance(n.op,ast.Div):
                if b==0: raise ValueError('Dzielenie przez zero.')
                return a/b
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in FUNCTIONS and len(n.args)==1 and not n.keywords:
            return FUNCTIONS[n.func.id](visit(n.args[0],depth+1))
        raise ValueError('Użyj x, liczb, + - * / ^ oraz sin, cos, tan, exp, log, sqrt, Abs.')
    result=visit(tree.body)
    if result.has(s.zoo,s.nan): raise ValueError('Wyrażenie nieokreślone.')
    return result

def scalar(value):
    text=str(value)
    if not re.fullmatch(r'-?\d{1,9}(?:[.,]\d{1,6}|/\d{1,9})?',text): raise ValueError('Elementy: liczby lub ułamki, np. 2/3.')
    result=s.Rational(text.replace(',','.'))
    if not result.is_finite: raise ValueError('Liczba musi być skończona.')
    return result

def matrix(data):
    if not isinstance(data,list) or not 1<=len(data)<=6 or any(not isinstance(r,list) or not 1<=len(r)<=6 for r in data) or len({len(r) for r in data})!=1:
        raise ValueError('Podaj prostokątną macierz JSON, maksymalnie 6 × 6.')
    return s.Matrix([[scalar(v) for v in row] for row in data])

def packed(m): return [[str(v) for v in row] for row in m.tolist()]

def integral_plot(f,primitive=None,bounds=None):
    lower,upper=(-5.,5.) if bounds is None else sorted(float(v) for v in bounds)
    if lower==upper:lower-=1;upper+=1
    curves=[]
    for name,expr in [('f(x) — funkcja podcałkowa',f),('F(x) — pierwotna, C = 0',primitive)]:
        if expr is None or expr.has(s.Integral):continue
        fn=s.lambdify(X,expr,modules='math')
        values=[]
        for i in range(201):
            x=lower+(upper-lower)*i/200
            try:
                y=float(fn(x));y=y if math.isfinite(y) and abs(y)<1e8 else None
            except (ValueError,TypeError,ZeroDivisionError,OverflowError):y=None
            values.append({'x':x,'y':y})
        if any(v['y'] is not None for v in values):curves.append({'label':name,'points':values})
    return {'curves':curves,'bounds':[str(v) for v in bounds] if bounds else None,
            'note':'Podgląd numeryczny; przerwy oznaczają brak rzeczywistej wartości lub pominięty fragment. Wykres nie jest dowodem.'}

def integral(r):
    from elementary_analysis import parsed
    f,original_domain=parsed(r.get('expression',''));mode=r.get('mode','indefinite')
    if mode not in ('indefinite','definite'): raise ValueError('Nieznany rodzaj całki.')
    # Restrict definite integrals to continuous real integrands on a finite closed interval.
    # This explicitly prevents silently assigning a principal value to a divergent integral.
    if mode=='definite':
        def integral_bound(value):
            try:return scalar(value)
            except ValueError:
                from integral_analysis import constant
                return constant(value)
        a,b=integral_bound(r.get('lower')),integral_bound(r.get('upper'))
        lo,hi=min(a,b),max(a,b)
        from sympy.calculus.util import continuous_domain
        try: domain=s.Intersection(original_domain,continuous_domain(f,X,s.S.Reals))
        except NotImplementedError: return {'status':'inconclusive','reason':'Nie potwierdzono ciągłości na przedziale.'}
        if s.Interval(lo,hi).is_subset(domain) is not True:
            return {'status':'unsupported','reason':'Całka niewłaściwa lub nieciągła: ten etap wymaga ciągłości na skończonym przedziale.'}
        result=s.integrate(f,(X,a,b))
        report={'status':'inconclusive' if result.has(s.Integral) else 'ok','result':str(result),'interval':[str(a),str(b)],'plot':integral_plot(f,bounds=(a,b)),'verification':'Sprawdzono ciągłość na całym przedziale; całkowanie symboliczne SymPy.'}
        if report['status']=='ok' and result.is_finite is True:
            primitive=s.integrate(f,X)
            if not primitive.has(s.Integral) and s.simplify(s.diff(primitive,X)-f)==0:
                at_a,at_b=primitive.subs(X,a),primitive.subs(X,b)
                if at_a.is_finite is True and at_b.is_finite is True and s.simplify(at_b-at_a-result)==0:
                    report['evaluation']={'primitive':str(primitive),'lower_value':str(at_a),'upper_value':str(at_b)}
        return report
    result=s.integrate(f,X)
    verified=not result.has(s.Integral) and s.simplify(s.diff(result,X)-f)==0
    return {'status':'ok' if verified else 'inconclusive','result':str(result)+' + C','derivative_check':bool(verified),'plot':integral_plot(f,result if verified else None),'scope':'Pierwotna lokalnie na przedziałach dziedziny rzeczywistej; stała C na każdej składowej.'}

def matrices(r):
    a=matrix(r.get('a'));op=r.get('operation','det')
    if op in ('det','inverse') and a.rows!=a.cols: raise ValueError('Ta operacja wymaga macierzy kwadratowej.')
    if op=='det': return {'status':'ok','result':str(a.det())}
    if op=='rank': return {'status':'ok','result':str(a.rank())}
    if op=='transpose': return {'status':'ok','result':packed(a.T)}
    if op=='inverse':
        if a.det()==0:return {'status':'singular','reason':'Macierz osobliwa: odwrotność nie istnieje.'}
        inv=a.inv();return {'status':'ok','result':packed(inv),'identity_check':a*inv==s.eye(a.rows)}
    b=matrix(r.get('b'))
    if op=='multiply':
        if a.cols!=b.rows: raise ValueError('Liczba kolumn A musi równać się liczbie wierszy B.')
        return {'status':'ok','result':packed(a*b)}
    if op=='add':
        if a.shape!=b.shape:raise ValueError('Macierze muszą mieć jednakowe rozmiary.')
        return {'status':'ok','result':packed(a+b)}
    if op=='solve':
        if b.cols!=1 or b.rows!=a.rows:raise ValueError('B musi być kolumną o liczbie wierszy jak A.')
        if a.rank()!=a.row_join(b).rank():return {'status':'inconsistent','reason':'Układ sprzeczny.'}
        solution,params=a.gauss_jordan_solve(b)
        return {'status':'underdetermined' if params.rows else 'ok','result':packed(solution),'parameters':[str(v) for v in params],'substitution_check':a*solution==b}
    raise ValueError('Nieznana operacja na macierzach.')

def truth(op,a,b=None):
    # Strong Kleene; matches the original training labels, not neural inference.
    neg=lambda v:{'T':'F','F':'T','U':'U'}[v]
    conj=lambda x,y:'F' if 'F' in (x,y) else 'U' if 'U' in (x,y) else 'T'
    disj=lambda x,y:'T' if 'T' in (x,y) else 'U' if 'U' in (x,y) else 'F'
    if op=='NOT':return neg(a)
    if op=='AND':return conj(a,b)
    if op=='OR':return disj(a,b)
    if op=='IMPLIES':return disj(neg(a),b)
    xor='U' if 'U' in (a,b) else 'T' if a!=b else 'F'
    if op=='XOR':return xor
    if op=='EQUIV':return neg(xor)
    raise ValueError('Nieznany operator.')

def logic(r):
    mode=r.get('mode','kleene');op=r.get('operator','AND')
    if mode not in ('classical','kleene'):raise ValueError('Wybierz logikę klasyczną lub Kleene’a.')
    if op not in ('NOT','AND','OR','XOR','IMPLIES','EQUIV'):raise ValueError('Nieznany operator.')
    states=['T','F'] if mode=='classical' else ['T','F','U']
    a,b=r.get('left','T'),r.get('right','U' if mode=='kleene' else 'F')
    if a not in states or (op!='NOT' and b not in states):raise ValueError('Stan niedozwolony w tej logice.')
    rows=[{'left':x,'right':None if op=='NOT' else y,'result':truth(op,x,y)} for x,y in ([(x,None) for x in states] if op=='NOT' else itertools.product(states,repeat=2))]
    return {'status':'ok','result':truth(op,a,b),'table':rows,'semantics':'klasyczna' if mode=='classical' else 'silna Kleene’a','source':'Sprawdzono zgodność z tabelą operatora.'}

def critical_points(request):
    from elementary_analysis import normal
    x,y=s.symbols('x y',real=True)
    raw=request.get('expression','')
    raw=re.sub(r'(?<![A-Za-z])([xy])([xy])(?![A-Za-z])',r'\1*\2',raw)
    raw=re.sub(r'(?<=\d)(?=y\b)', '*', raw)
    text=normal(raw)
    for node in ast.walk(ast.parse(text,mode='eval')):
        if isinstance(node,ast.BinOp) and isinstance(node.op,ast.Div) and any(
            isinstance(part,ast.Name) and part.id in ('x','y') for part in ast.walk(node.right)
        ):
            return {'status':'unsupported','reason':'Mianownik zależy od x lub y, więc dziedzina wymaga osobnej analizy.'}
        if isinstance(node,ast.BinOp) and isinstance(node.op,ast.Pow) and (
            not isinstance(node.right,ast.Constant) or type(node.right.value) is not int or node.right.value<0
        ):
            return {'status':'unsupported','reason':'Podaj wielomian o nieujemnych całkowitych wykładnikach.'}
    f=expression(text,extra_symbols={'x':x,'y':y})
    try:
        polynomial=s.Poly(f,x,y,domain=s.QQ)
    except (s.PolynomialError,s.polys.polyerrors.CoercionFailed):
        return {'status':'unsupported','reason':'Obsługuję wielomiany stopnia co najwyżej 2 o współczynnikach wymiernych, na całej płaszczyźnie.'}
    if polynomial.total_degree()>2:
        return {'status':'unsupported','reason':'Ten tryb klasyfikuje punkty krytyczne wielomianów stopnia co najwyżej 2.'}
    gradient=[s.diff(f,v) for v in (x,y)]
    hessian=s.hessian(f,(x,y))
    solution=s.linsolve(gradient,(x,y)) if any(gradient) else s.FiniteSet(s.Tuple(x,y))
    result={'status':'ok','gradient':[str(v) for v in gradient],
            'hessian':[[str(v) for v in row] for row in hessian.tolist()],
            'determinant':str(hessian.det()),'trace':str(hessian.trace())}
    if solution==s.S.EmptySet:
        return dict(result,classification='no_critical_points',points=[])
    point=next(iter(solution))
    result['points']=[str(v) for v in point]
    result['isolated']=not any(v.free_symbols for v in point)
    det,trace=hessian.det(),hessian.trace()
    if det<0:
        return dict(result,classification='saddle')
    if trace==0:
        return dict(result,classification='constant')
    return dict(result,classification='minimum' if trace>0 else 'maximum')


def validate_integral(r):
    from elementary_analysis import parsed
    from integral_analysis import constant
    from sympy.calculus.util import continuous_domain

    def number(raw):
        from elementary_analysis import normal
        value = expression(normal(raw))
        if value.is_real is not True or value.is_finite is not True:
            raise ValueError("Wymagana skończona liczba rzeczywista.")
        return value

    def verdict(status, step, answer):
        return dict(status=status, step=step, answer=answer)

    try:
        f, domain = parsed(r['expression'])
        a, b = constant(r['lower']), constant(r['upper'])
        interval = s.Interval(min(a,b), max(a,b))
        domain = s.Intersection(domain, continuous_domain(f,X,s.S.Reals))
        if interval.is_subset(domain) is not True:
            return verdict('unsupported','problem','Sprawdzam całki z funkcji ciągłych na całym przedziale. Tu ten warunek nie jest spełniony.')
    except (ValueError, NotImplementedError):
        return verdict('needs_data','problem','Nie udało się sprawdzić wzoru i granic całki.')

    if not r.get('primitive'):
        return verdict('needs_data','primitive','Podaj pierwszy krok w osobnym wierszu, np. F(x) = x^3/3.')
    try:
        primitive, domain = parsed(r['primitive'])
        domain = s.Intersection(domain, continuous_domain(primitive,X,s.S.Reals))
        derivative = s.simplify(s.diff(primitive,X))
        if interval.is_subset(domain) is not True:
            return verdict('incorrect','primitive','Krok 1. Podana funkcja pierwotna nie jest określona na całym przedziale.')
    except (ValueError, NotImplementedError):
        return verdict('needs_data','primitive','Nie udało się sprawdzić wzoru F(x).')
    equal = (derivative-f).equals(0)
    if equal is not True:
        return verdict('incorrect' if equal is False else 'unverified','primitive',
                       f"Krok 1. Pochodna podanego F(x) to {derivative}, a ma dawać {f}.")

    if not r.get('upper_value') or not r.get('lower_value'):
        return verdict('needs_data','substitution','Krok 1 jest poprawny. Podaj podstawienie w formie F(b) − F(a), wpisując wartości w nawiasach, np. Podstawienie: (8/3) - (0).')
    at_b, at_a = primitive.subs(X,b), primitive.subs(X,a)
    try:
        given_b, given_a = number(r['upper_value']), number(r['lower_value'])
    except ValueError:
        return verdict('needs_data','substitution','Krok 2. Podaj dwie wartości liczbowe w formie (F(b)) - (F(a)).')
    checks = ((given_b-at_b).equals(0), (given_a-at_a).equals(0))
    if checks != (True, True):
        return verdict('incorrect' if False in checks else 'unverified','substitution',
                       f"Krok 2. Oczekuję F({b}) − F({a}) = ({at_b}) − ({at_a}).")

    if not r.get('result'):
        return verdict('needs_data','result','Funkcja pierwotna i podstawienie są poprawne. Dopisz Wynik: …')
    expected = s.simplify(at_b-at_a)
    try:
        equal = (number(r['result'])-expected).equals(0)
    except ValueError:
        return verdict('needs_data','result','Krok 3. Podaj wynik w postaci liczby lub dokładnego wyrażenia.')
    if equal is not True:
        return verdict('incorrect' if equal is False else 'unverified','result',
                       f"Krok 3. Różnica ({at_b}) − ({at_a}) wynosi {expected}.")
    return verdict('correct',None,f"Rozwiązanie poprawne. Pochodna F(x) daje {f}, a F({b}) − F({a}) = {expected}.")


def run(r):
    if not isinstance(r,dict):raise ValueError('Wymagany obiekt JSON.')
    task=r.get('task')
    if task=='validate_integral':return validate_integral(r)
    if task=='critical_points':return critical_points(r)
    if task=='relations':
        if r.get('model')=='student':
            from relation_student import run_student
            return run_student(r)
        if r.get('model')=='conversion':
            from physical_units import convert
            return convert(r)
        from relations import solve_relation
        return solve_relation(r)
    if task=='study_check':
        from study_support import check
        return check(r)
    if task=='audit':
        from reasoning_audit import audit
        return audit(r)
    if task not in ('integral','matrix','logic'):raise ValueError('Nieznany rodzaj zadania.')
    return {'task':task,'engine':'SymPy / jawne reguły logiki','learned_inference':False}|{'integral':integral,'matrix':matrices,'logic':logic}[task](r)
