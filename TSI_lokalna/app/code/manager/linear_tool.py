"""Exact affine equations in one real variable, before costly learned routing."""
import ast,re
import sympy as s
from academic import expression,X
from physical_units import plain
from math_notation import implicit

INSTRUCTIONS={'rozwiaz rownanie','rozwiaz rownanie liniowe','rozwiaz','wyznacz niewiadoma',
              'znajdz miejsce zerowe','wyznacz rozwiazania rownania','oblicz x','wyznacz x'}

def run(request):
    if plain(request.get('instruction','')).strip(' .?!') not in INSTRUCTIONS:return None
    raw=request.get('expression','')
    if not isinstance(raw,str) or not 1<=len(raw)<=180:return None
    text=raw.replace('−','-').replace('×','*').replace('÷','/').replace('²','**2').replace('³','**3').replace('^','**')
    text=implicit(text)[0]
    if re.search(r'[^0-9x\s+*/().=\-]',text):return None
    if text.count('=')>1:return None
    sides=text.split('=') if '=' in text else [text,'0']
    for side in sides:
        try:tree=ast.parse(side.strip(),mode='eval')
        except SyntaxError:return None
        for node in ast.walk(tree):
            if isinstance(node,ast.BinOp) and isinstance(node.op,ast.Div) and any(isinstance(n,ast.Name) for n in ast.walk(node.right)):return None
            if isinstance(node,ast.BinOp) and isinstance(node.op,ast.Pow) and not (isinstance(node.right,ast.Constant) and type(node.right.value) is int and 0<=node.right.value<=12):return None
    try:
        left,right=map(expression,sides);difference=s.expand(left-right);poly=s.Poly(difference,X)
        if poly.degree()>1:return None
    except (ValueError,s.PolynomialError):return None
    a,b=difference.coeff(X),difference.subs(X,0)
    if a==0:
        solutions=[];solution_set='Reals' if b==0 else 'EmptySet'
        proof='Każda liczba rzeczywista spełnia równanie: po uproszczeniu obie strony są równe.' if b==0 else 'Równanie sprzeczne: po uproszczeniu otrzymano '+str(b)+' = 0.'
    else:
        value=s.cancel(-b/a);assert s.simplify(difference.subs(X,value))==0
        solutions=[str(value)];solution_set='{'+str(value)+'}';proof='✓ Dokładne rozwiązanie równania liniowego i sprawdzenie przez podstawienie · reszta 0'
    return {'status':'Wykonano','intent':'Rozwiązanie równania','equation':raw if '=' in raw else raw+' = 0',
            'solutions':solutions,'solution_set':solution_set,'coefficients':{'a':str(a),'b':str(b)},'points':[],
            'proof':proof,'method':'exact_affine_tool','source':'Dokładne narzędzie dla równania a*x+b=0. Dziedzina: liczby rzeczywiste; mianowniki nie mogą zawierać x.'}
