"""Controlled optimization models: exact calculus on polynomial objectives."""
from pathlib import Path
import hashlib
import json
import re
import subprocess
import sys

import sympy as sp


def equal(a,b):
    return a==b or sp.simplify(a-b)==0


def analyze(expression, x, lower, upper, open_bounds, goal, bindings):
    domain=sp.Interval(lower,upper,left_open=open_bounds,right_open=open_bounds)
    derivative=sp.diff(expression,x)
    second=sp.diff(derivative,x)
    plain=sp.Symbol(str(x))
    algebraic=[] if derivative==0 else sp.solve(derivative.xreplace({x:plain}),plain)
    candidates=[];critical=[];rejected=[];boundaries=[]
    def candidate(point,kind):
        value=sp.simplify(expression.subs(x,point))
        candidates.append({'point':point,'value':value,'attained':True,'kind':kind})
    for root in algebraic:
        if root.is_real is not True or domain.contains(root)!=sp.true:
            rejected.append({'x':str(root),'reason':'Poza dziedzina dopuszczalna lub pierwiastek nierzeczywisty.'})
            continue
        critical.append({'x':str(root),'value':str(sp.simplify(expression.subs(x,root))),
                         'second_derivative':str(sp.simplify(second.subs(x,root)))})
        candidate(root,'critical')
    for point,direction,included in [(lower,'+',not open_bounds and lower.is_finite),(upper,'-',not open_bounds and upper.is_finite)]:
        value=sp.simplify(expression.subs(x,point)) if included else sp.limit(expression,x,point,dir=direction)
        boundaries.append({'x':str(point),'value':str(value),'included':bool(included),'direction':direction})
        candidates.append({'point':point,'value':value,'attained':bool(included),'kind':'boundary'})
    if derivative==0:
        point=(lower+upper)/2 if lower.is_finite and upper.is_finite else sp.S.Zero
        candidate(point,'constant_objective')
    values=[item['value'] for item in candidates]
    best=sp.simplify(sp.Min(*values) if goal=='min' else sp.Max(*values))
    attaining=[];seen=set()
    for item in candidates:
        if item['attained'] and equal(item['value'],best) and str(item['point']) not in seen:
            seen.add(str(item['point']));attaining.append(item['point'])
    solutions=[{name:str(sp.simplify(value.subs(x,point))) for name,value in bindings.items()} for point in attaining]
    result={'status':'optimized' if attaining else 'no_optimum','objective':str(expression),'goal':goal,
            'domain_interval':str(domain),'derivative':str(derivative),'second_derivative':str(second),
            'derivative_roots':[str(r) for r in algebraic], 'critical_set':str(domain) if derivative==0 else None,
            'critical_points':critical,'rejected_critical_points':rejected,'boundaries':boundaries,
            'optimal_value':str(best),'attained':bool(attaining),'solutions':solutions,
            'optimum_set':str(domain) if derivative==0 else None,
            'proof_scope':'Wielomian stopnia do 3 na podanym przedziale: wszystkie punkty stacjonarne oraz wartosci/granice na brzegach.'}
    if not attaining:
        result['reason']='Funkcja jest nieograniczona w zadanym kierunku.' if best in (sp.oo,-sp.oo) else 'Kres istnieje, ale jest osiagany tylko na wykluczonym brzegu. Optimum nie istnieje.'
    return result


def formulate_optimization(text):
    from text_model import NUMBER,normalize
    if not isinstance(text,str) or not text.strip() or len(text)>1000:
        return None
    t=normalize(text)
    u=r'\d{1,9}(?:[.,]\d{1,6})?'
    polynomial=rf'(?P<a>-?(?:{u})?)\s*\*?\s*x(?:\*\*2|\^2|2)\s*(?P<bsign>[+-])\s*(?P<b>{u})\s*\*?\s*x\s*(?P<csign>[+-])\s*(?P<c>{u})'
    patterns=[
        ('rectangle',rf'prostokat ma obwod (?P<perimeter>{NUMBER}) (?P<unit>mm|cm|m) wyznacz (?P<goal>najwieksze|najmniejsze) pole'),
        ('box',rf'z arkusza o wymiarach (?P<length>{NUMBER}) (?P<unit>mm|cm|m) na (?P<width>{NUMBER}) (?P=unit) wycina sie w rogach jednakowe kwadraty i zagina boki tworzac pudelko bez pokrywki wyznacz (?P<goal>najwieksza|najmniejsza) objetosc'),
        ('squares',rf'suma dwoch liczb rzeczywistych wynosi (?P<total>{NUMBER}) wyznacz (?P<goal>najmniejsza|najwieksza) sume ich kwadratow'),
        ('quadratic_interval',rf'funkcja celu f\(x\)\s*=\s*{polynomial} wyznacz (?P<goal>minimum|maksimum) na przedziale domknietym od (?P<lower>{NUMBER}) do (?P<upper>{NUMBER})'),
    ]
    found=next(((kind,m) for kind,pattern in patterns if (m:=re.fullmatch(pattern,t))),None)
    base={'schema':'tsi.optimization/1','task_kind':'optimization','input':text,
          'method':'controlled_model_and_exact_calculus','learned_language_model':False}
    if found is None:
        if any(token in t for token in ('najwieksz','najmniejsz','minimum','maksimum','maksymal','minimal','optymal','funkcja celu')):
            return base|{'status':'needs_clarification','reason':'Podaj pelny obslugiwany opis funkcji celu i ograniczen; nie pomijam dodatkowych warunkow.'}
        return None
    kind,match=found;g=match.groupdict()
    number=lambda v:sp.Rational(v.replace(',','.'))
    values={k:number(v) for k,v in g.items() if k not in ('unit','goal','a','bsign','csign')}
    goal='min' if g['goal'].startswith(('najmniej','mini')) else 'max'
    x=sp.Symbol('x',real=True)
    if kind=='rectangle':
        p=values['perimeter']
        if p<=0:return base|{'status':'inconsistent','reason':'Obwod musi byc dodatni.'}
        y=p/2-x;expression=sp.expand(x*y);lower,upper=sp.S.Zero,p/2;opened=True
        names={'x':'pierwszy bok','y':'drugi bok'};bindings={'x':x,'y':y}
        equations=[f'2*(x+y) = {p}'];unit=g['unit']+'²'
    elif kind=='box':
        length,width=values['length'],values['width']
        if min(length,width)<=0:return base|{'status':'inconsistent','reason':'Wymiary arkusza musza byc dodatnie.'}
        expression=sp.expand(x*(length-2*x)*(width-2*x));lower,upper=sp.S.Zero,min(length,width)/2;opened=True
        names={'x':'bok wycinanego kwadratu i wysokosc','a':'dlugosc dna','b':'szerokosc dna'}
        bindings={'x':x,'a':length-2*x,'b':width-2*x};equations=[f'a = {length} - 2*x',f'b = {width} - 2*x'];unit=g['unit']+'³'
    elif kind=='squares':
        total=values['total'];expression=sp.expand(x**2+(total-x)**2);lower,upper=-sp.oo,sp.oo;opened=True
        names={'x':'pierwsza liczba','y':'druga liczba'};bindings={'x':x,'y':total-x};equations=[f'x+y = {total}'];unit='number'
    else:
        a=sp.S.One if not g['a'] else -sp.S.One if g['a']=='-' else number(g['a'])
        b=values['b']*(1 if g['bsign']=='+' else -1);c=values['c']*(1 if g['csign']=='+' else -1)
        values.update(a=a,b=b,c=c)
        lower,upper=values['lower'],values['upper']
        if lower>upper:return base|{'status':'inconsistent','reason':'Dolna granica przedzialu nie moze przekraczac gornej.'}
        expression=a*x**2+b*x+c;opened=False;names={'x':'argument rzeczywisty'};bindings={'x':x};equations=[];unit='number'
    result=analyze(expression,x,lower,upper,opened,goal,bindings)
    return base|result|{'family':kind,'variables':names,'equations':equations,
        'givens':{k:str(v) for k,v in values.items()},'unit':g.get('unit','number'),'objective_unit':unit,
        'constraints':[f'{lower} < x < {upper}' if opened else f'{lower} <= x <= {upper}'],
        'assumptions':['Zmienna jest rzeczywista; model idealny bez grubosci materialu.'] if kind=='box' else ['Zmienna rzeczywista; brzegi dziedziny zgodne z podanymi ograniczeniami.'],
        'model_limit':'Kontrolowana gramatyka; nie dowod rozumienia dowolnego zadania akademickiego.'}


def validate_optimization(result,output_directory,adapter_path=None):
    if 'objective' not in result:return result
    validator=Path(adapter_path).resolve().parents[1]/'math_validator' if adapter_path else Path(__file__).resolve().parents[1]/'math_validator'
    worker='''import json,sys
from sympy_bridge import SymPyBridge
r=json.load(sys.stdin)
d=SymPyBridge(r['objective']).diff('x')
roots=SymPyBridge(d['result']).solve('x') if d.get('status')=='ok' and d.get('result')!='0' else {'status':'ok','solutions':[]}
print(json.dumps({'derivative':d,'stationary':roots}))
'''
    run=subprocess.run([sys.executable,'-B','-c',worker],cwd=validator,input=json.dumps({'objective':result['objective']}),
        capture_output=True,text=True,encoding='utf-8',check=True,timeout=30)
    check=json.loads(run.stdout)
    ours=sp.sympify(result['derivative']);actual=sp.sympify(check['derivative']['result'])
    roots=[sp.sympify(v) for v in result['derivative_roots']]
    actual_roots=[sp.sympify(v) for v in check['stationary']['solutions']]
    agrees=equal(ours,actual) and len(roots)==len(actual_roots) and all(any(equal(r,v) for v in actual_roots) for r in roots)
    result=result|{'validator_agrees':bool(agrees),'validator':check,
        'validator_scope':'Istniejacy SymPyBridge: pochodna i pierwiastki pochodnej. Ograniczenia, brzegi i globalne optimum sprawdzane osobno.',
        'validator_source_sha256':hashlib.sha256((validator/'sympy_bridge.py').read_bytes()).hexdigest()}
    if not agrees:result['status']='validation_failed'
    out=Path(output_directory);out.mkdir(parents=True,exist_ok=True)
    (out/'optimization_result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    return result
