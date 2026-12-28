"""Bounded explicit workspace intents; polynomial tools without neural startup or PNG rendering."""
import ast,re,math,sys
from pathlib import Path
from physical_units import plain
import sympy as s
VALIDATOR=Path(__file__).resolve().parents[1]/'math_validator'
GOALS={
 'obok obrazu funkcji przygotuj obliczenie jej pierwiastkow':'solve_plot',
 'rozwiaz rownanie i narysuj wykres':'solve_plot',
 'wyznacz rozwiazania rownania':'solve',
 'rozwiaz rownanie':'solve',
 'pokaz wykres funkcji':'plot',
 'narysuj wykres funkcji':'plot',
}

def run(request,normalized):
    goal=GOALS.get(plain(request.get('instruction','')).strip(' .?!'))
    if goal is None:return None
    # Keep the original domain: a variable denominator or unsupported operation
    # must use the existing domain-aware path rather than disappear in simplification.
    try:
        tree=ast.parse(normalized,mode='eval')
        nodes=list(ast.walk(tree))
        if len(nodes)>64:return None
        allowed=(ast.Expression,ast.BinOp,ast.UnaryOp,ast.Add,ast.Sub,ast.Mult,ast.Div,ast.Pow,ast.UAdd,ast.USub,ast.Name,ast.Load,ast.Constant)
        for n in nodes:
            if not isinstance(n,allowed):return None
            if isinstance(n,ast.Name) and n.id!='x':return None
            if isinstance(n,ast.Constant) and (type(n.value) not in (int,float) or not math.isfinite(n.value) or abs(n.value)>1e6):return None
            if isinstance(n,ast.BinOp) and isinstance(n.op,ast.Div):
                if any(isinstance(v,ast.Name) for v in ast.walk(n.right)):return None
            if isinstance(n,ast.BinOp) and isinstance(n.op,ast.Pow):
                if not isinstance(n.right,ast.Constant) or type(n.right.value) is not int or not 0<=n.right.value<=6:return None
        from academic import expression,X
        expr=expression(normalized);poly=s.Poly(expr,X)
        if poly.degree()>6 or expr.has(s.zoo,s.nan,s.oo,-s.oo):return None
    except (ValueError,SyntaxError,TypeError,s.PolynomialError):return None
    validator=VALIDATOR
    if str(validator) not in sys.path:sys.path.insert(0,str(validator))
    solutions=[];proof='✓ Wykres bez szukania pierwiastków'
    if goal!='plot':
        from sympy_bridge import SymPyBridge
        result=SymPyBridge(str(expr)).solve('x')
        if result.get('status')!='ok':return None
        solutions=result.get('solutions',[])
        # Audit the original polynomial, not only the returned root strings.
        if not all(s.simplify(expr.subs(X,s.sympify(v)))==0 for v in solutions):raise ValueError('Nie potwierdzono podstawienia pierwiastków.')
        proof='✓ Sprawdzone podstawieniem · reszta 0' if solutions else 'Brak pierwiastków zwróconych przez solver.'
        if poly.is_zero:return None  # Preserve the established handling of identities.
    points=[]
    if goal!='solve':
        if poly.degree()<=0:
            low,high=float(request.get('x_min',-10)),float(request.get('x_max',10))
            points=[{'x':low+(high-low)*i/399,'y':float(expr)} for i in range(400)]
        else:
            from plot import plot_to_dict
            plot=plot_to_dict(str(expr),request.get('x_min',-10),request.get('x_max',10),400)
            if plot.get('status')!='ok':return None
            points=[{'x':x,'y':y} for x,y in zip(plot['xs'],plot['ys'])]
    raw=request.get('expression','')
    return dict(status='Wykonano',intent={'solve':'Rozwiązanie równania','solve_plot':'Rozwiązanie i wykres','plot':'Sam wykres'}[goal],equation=raw+(' = 0' if goal!='plot' and '=' not in raw else ''),solutions=solutions,points=points,proof=proof,method='explicit_polynomial_workspace',source='Obliczenie lokalnego walidatora; jawny cel i wielomian stopnia do 6.')
