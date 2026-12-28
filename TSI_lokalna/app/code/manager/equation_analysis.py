"""Exact, bounded rational-function study, preserving every original denominator."""
import ast, math, json, sys, re
import sympy as s
X=s.Symbol('x', real=True)

def parse(raw):
    from math_notation import implicit
    for a,b in [('−','-'),('×','*'),('÷','/'),('²','**2'),('³','**3'),('^','**')]:raw=raw.replace(a,b)
    raw=implicit(raw)[0]
    if not 0<len(raw)<=180:raise ValueError('Wyrażenie: 1–180 znaków. / Expression: 1–180 characters.')
    tree=ast.parse(raw.strip(),mode='eval')
    if len(list(ast.walk(tree)))>65:raise ValueError('Zbyt złożone wyrażenie. / Expression too complex.')
    excluded=[]
    def bounded(e):
        n,d=s.fraction(s.cancel(e))
        for p in (n,d):
            poly=s.Poly(p,X)
            if poly.degree()>6 or any(abs(v)>10**12 for v in poly.all_coeffs()):raise ValueError('Zakres: stopień do 6 i ograniczone współczynniki. / Scope: degree up to 6 and bounded coefficients.')
        return e
    def visit(n,depth=0):
        if depth>14:raise ValueError('Zbyt głębokie wyrażenie. / Expression too deep.')
        if isinstance(n,ast.Constant) and type(n.value) in (int,float) and math.isfinite(n.value) and abs(n.value)<=1e6:return s.Rational(str(n.value))
        if isinstance(n,ast.Name) and n.id=='x':return X
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.UAdd,ast.USub)):
            a=visit(n.operand,depth+1);return -a if isinstance(n.op,ast.USub) else a
        if isinstance(n,ast.BinOp):
            a=visit(n.left,depth+1);b=visit(n.right,depth+1)
            if isinstance(n.op,ast.Add):v=a+b
            elif isinstance(n.op,ast.Sub):v=a-b
            elif isinstance(n.op,ast.Mult):v=a*b
            elif isinstance(n.op,ast.Div):
                if b==0:raise ValueError('Dzielenie przez zero. / Division by zero.')
                excluded.extend(real_roots(s.fraction(s.cancel(b))[0]));v=a/b
            elif isinstance(n.op,ast.Pow):
                if not b.is_Integer or abs(b)>6:raise ValueError('Potęga całkowita od -6 do 6. / Integer exponent from -6 to 6.')
                if b<0:
                    if a==0:raise ValueError('Dzielenie przez zero. / Division by zero.')
                    excluded.extend(real_roots(s.fraction(s.cancel(a))[0]))
                v=a**b
            else:raise ValueError('Nieobsługiwane działanie. / Unsupported operation.')
            return bounded(v)
        raise ValueError('Analiza pełna: wielomiany i funkcje wymierne zmiennej x. / Full analysis: polynomials and rational functions of x.')
    return bounded(visit(tree.body)),excluded

def real_roots(e):
    if e==0:return []
    p=s.Poly(e,X)
    if p.degree()>12:raise ValueError('Zbyt wysoki stopień analizy. / Analysis degree too high.')
    return list(dict.fromkeys(p.real_roots()))
def num(v):return float(s.N(v,16))
def ordered(v):return sorted(set(v),key=num)
def val(e,x):
    try:
        y=float(e.subs(X,x))
        return y if math.isfinite(y) and abs(y)<1e10 else None
    except (ValueError,TypeError,ZeroDivisionError,OverflowError):return None

def analyze(r):
    if 'integral_mode' in r:
        from integral_analysis import analyze as integral_study
        return integral_study(r)
    raw=r.get('expression','')
    if isinstance(raw,str) and (re.search(r'\b(?:sqrt|sin|cos|tan|exp|log|Abs|pi|E|e)\b',raw) or '√' in raw or 'π' in raw or 'ℯ' in raw or '𝑒' in raw):
        from elementary_analysis import analyze as elementary
        try:return elementary(r)
        except NotImplementedError:raise ValueError("Nie rozstrzygnięto dziedziny lub własności tego wzoru. Uprość zapis. / The domain or properties could not be decided. Simplify the expression.")
    if not isinstance(raw,str) or raw.count('=')>1:raise ValueError('Podaj jeden wzór albo równanie. / Enter one expression or equation.')
    lo,hi=float(r.get('x_min',-10)),float(r.get('x_max',10))
    if not all(map(math.isfinite,(lo,hi))) or lo>=hi or max(abs(lo),abs(hi),hi-lo)>1e6:raise ValueError('Niepoprawny zakres wykresu. / Invalid plot interval.')
    lang='en' if r.get('language')=='en' else 'pl'
    def tr(pl,en):return en if lang=='en' else pl
    parts=raw.split('=');left,ex=parse(parts[0]);right,ex2=parse(parts[1]) if len(parts)==2 else (s.S.Zero,[])
    exclusions=ordered(ex+ex2);f=s.cancel(left-right);n,d=s.fraction(f)
    roots=ordered([v for v in real_roots(n) if v not in exclusions]) if n!=0 else []
    domain=s.Complement(s.S.Reals,s.FiniteSet(*exclusions))
    solution=domain if n==0 else s.FiniteSet(*roots)
    derivative=s.cancel(s.diff(f,X));dn,dd=s.fraction(derivative)
    critical=ordered([v for v in real_roots(dn) if v not in exclusions]) if dn!=0 else []
    boundaries=ordered(exclusions+critical);ends=[-s.oo]+boundaries+[s.oo];monotonic=[];signs=[]
    for a,b in zip(ends,ends[1:]):
        probe=(s.S.Zero if a==-s.oo and b==s.oo else b-1 if a==-s.oo else a+1 if b==s.oo else (a+b)/2)
        sign=s.sign(derivative.subs(X,probe));signs.append(int(sign))
        monotonic.append({'bounds':[None if a==-s.oo else num(a),None if b==s.oo else num(b)],'interval':'('+str(a).replace('-oo','−∞')+', '+str(b).replace('oo','∞')+')','direction':tr('stała','constant') if sign==0 else tr('rośnie','increasing') if sign>0 else tr('maleje','decreasing')})
    extrema=[]
    for c in critical:
        i=boundaries.index(c)
        kind='minimum' if signs[i]<0 and signs[i+1]>0 else 'maximum' if signs[i]>0 and signs[i+1]<0 else None
        if kind:extrema.append({'x':str(c),'y':str(s.simplify(f.subs(X,c))),'kind':kind,'plot_x':num(c),'plot_y':num(f.subs(X,c))})
    discontinuities=[]
    for c in exclusions:
        minus=s.limit(f,X,c,dir='-');plus=s.limit(f,X,c,dir='+')
        hole=minus==plus and minus.is_finite is True
        discontinuities.append({'x':str(c),'position':num(c),'kind':'hole' if hole else 'pole','left':str(minus),'right':str(plus),'y':num(minus) if hole else None})
    quotient,rem=s.div(n,d,X);asymptote=str(quotient) if s.degree(d,X)>0 and quotient!=f else None
    curves=[]
    definitions=[('f(x) = '+str(f),f,'function')]
    if len(parts)==2:definitions=[(tr('Lewa strona','Left side')+' = '+str(left),left,'left'),(tr('Prawa strona','Right side')+' = '+str(right),right,'right')]+definitions
    if asymptote is not None:definitions.append(('y = '+asymptote,quotient,'asymptote'))
    definitions.append(("f′(x) = "+str(derivative),derivative,'derivative'))
    # Every excluded input is inserted, so a line cannot bridge a pole or hole.
    xs=sorted(set([lo+(hi-lo)*i/400 for i in range(401)]+[num(c) for c in exclusions if lo<=num(c)<=hi]))
    for label,e,role in definitions:
        fn=s.lambdify(X,e,modules='math')
        def sample(x):
            if any(abs(x-num(c))<1e-12*max(1,abs(x)) for c in exclusions):return None
            try:
                y=float(fn(x));return y if math.isfinite(y) and abs(y)<1e10 else None
            except (ValueError,TypeError,ZeroDivisionError,OverflowError):return None
        pts=[{'x':x,'y':sample(x)} for x in xs]
        curves.append({'label':label,'role':role,'points':pts,'holes':[{'x':num(c),'y':val(e,c)} for c in exclusions if val(e,c) is not None]})
    learned=None
    if r.get('learned_signal') is True:
        points=next(c['points'] for c in curves if c['role']=='function')
        if all(p['y'] is not None for p in points) and not any(lo<=num(c)<=hi for c in exclusions):
            from pathlib import Path
            native=Path(__file__).resolve().parents[1]/'tsi_universal'
            sys.path.insert(0,str(native))
            import torch
            torch.set_num_threads(1)
            from signal_analysis import SignalAnalysis
            learned=SignalAnalysis(native).analyze([p['y'] for p in points[::2]])
        else:learned={'status':'unresolved','reason':'discontinuous_window'}
    checks=[{'x':str(v),'residual':str(s.simplify(f.subs(X,v))),'verified':s.simplify(f.subs(X,v))==0} for v in roots]
    sign_intervals=[]
    sign_bounds=[-s.oo]+ordered(exclusions+roots)+[s.oo]
    for a,b in zip(sign_bounds,sign_bounds[1:]):
        probe=s.S.Zero if a==-s.oo and b==s.oo else b-1 if a==-s.oo else a+1 if b==s.oo else (a+b)/2
        sign=s.sign(f.subs(X,probe))
        if sign in (-1,0,1):sign_intervals.append({'interval':'('+str(a).replace('-oo','−∞')+', '+str(b).replace('oo','∞')+')','bounds':[None if a==-s.oo else num(a),None if b==s.oo else num(b)],'sign':int(sign)})
    rows=[{'label':tr('Badana funkcja','Studied function'),'value':'f(x) = '+str(f)}, {'label':tr('Dziedzina oryginalnego zapisu','Domain of original expression'),'value':'ℝ' if not exclusions else 'ℝ \\ {'+', '.join(map(str,exclusions))+'}'}, {'label':tr('Zbiór rozwiązań f(x)=0','Solution set f(x)=0'),'value':str(solution)}, {'label':tr('Pochodna','Derivative'),'value':str(derivative)}, {'label':tr('Przecięcie z osią y','Y intercept'),'value':str(f.subs(X,0)) if s.S.Zero not in exclusions else tr('poza dziedziną','outside domain')}]
    rows.extend({'label':tr('Granica dla x → ','Limit as x → ')+str(endpoint),'value':str(s.limit(f,X,endpoint))} for endpoint in (-s.oo,s.oo))
    if asymptote is not None:rows.append({'label':tr('Asymptota wielomianowa przy ±∞','Polynomial asymptote at ±∞'),'value':'y = '+asymptote})
    notes=[tr('Wzrost, spadek i ekstrema dotyczą f(x), czyli różnicy stron równania.','Monotonicity and extrema describe f(x), the difference between the equation sides.') if len(parts)==2 else tr('Własności dotyczą całej dziedziny; przedział ogranicza tylko wykres.','Properties cover the whole domain; the interval only limits the plot.')]
    if n==0:notes.append(tr('Tożsamość w dziedzinie oryginalnego zapisu.','Identity on the original domain.'))
    elif not roots:notes.append(tr('Brak rozwiązań rzeczywistych.','No real solutions.'))
    else:notes.append(tr('Wszystkie rzeczywiste zera licznika sprawdzono z wykluczeniami i podstawieniem.','All real numerator roots were checked against exclusions and by substitution.'))
    if exclusions:notes.append(tr('Skrócenie wzoru nie przywraca wykluczonych argumentów.','Cancellation does not restore excluded inputs.'))
    return {'sign_intervals':sign_intervals,'learned_signal':learned,'status':'ok','expression':raw,'function':str(f),'domain':str(domain),'solution_set':str(solution),'root_points':[num(v) for v in roots],'roots':[str(v) for v in roots],'checks':checks,'rows':rows,'monotonic':monotonic,'extrema':extrema,'discontinuities':discontinuities,'asymptote':asymptote,'curves':curves,'notes':notes,'language':lang,'method':'exact_rational_study','scope':tr('Dokładna analiza wymierna; wykres jest podglądem numerycznym.','Exact rational analysis; the graph is a numerical preview.')}

if __name__=='__main__':
    try:print(json.dumps(analyze(json.load(sys.stdin)),ensure_ascii=True,allow_nan=False))
    except (ValueError,TypeError,SyntaxError,s.PolynomialError) as e:print(json.dumps({'error':str(e)},ensure_ascii=True))
