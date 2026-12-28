"""Exact perimeter/area, dimensions, and explicit named-quantity models."""
import re
import sympy as s
from physical_units import parse_unit,dim
from figure_geometry import geometry,cross,sub

NAMES={'square':'kwadrat','rectangle':'prostokąt','triangle':'trójkąt','circle':'koło','parallelogram':'równoległobok','rhombus':'romb','trapezoid':'trapez'}
FIELDS={'a':'bok a / podstawa a','b':'bok b / podstawa b','c':'bok c','d':'bok d / średnica','h':'wysokość do podanej podstawy','r':'promień','area':'pole','perimeter':'obwód'}
EQUATIONS={'square':['area-a*a','perimeter-4*a'],'rectangle':['area-a*b','perimeter-2*(a+b)'],'triangle':['2*area-a*h','perimeter-a-b-c'],'circle':['area-pi*r*r','perimeter-2*pi*r','d-2*r'],'parallelogram':['area-a*h','perimeter-2*(a+b)'],'rhombus':['area-a*h','perimeter-4*a'],'trapezoid':['2*area-(a+b)*h','perimeter-a-b-c-d']}

def number(value):
    text=str(value).strip().replace('π','pi').replace(',','.').replace(' ','')
    match=re.fullmatch(r'(?P<co>-?\d{1,8}(?:\.\d{1,6})?)?(?P<pi>\*?pi)?(?:/(?P<den>\d{1,8}))?',text)
    if not match or not(match['co'] or match['pi']):
        from academic import expression as constant_expression
        result=constant_expression(text)
        if result.free_symbols or result.is_real is not True or result.is_finite is not True or abs(result)>10**12:raise ValueError('Podaj skończoną liczbę rzeczywistą bez niewiadomych / Enter a finite real number without unknowns.')
        return result
    den=int(match['den'] or '1')
    if not den:raise ValueError('Mianownik nie może być zerem.')
    return s.Rational(match['co'] or '1')*(s.pi if match['pi'] else 1)/den

def unit(text,power):
    parsed=parse_unit(text)
    if parsed.dimensions!=dim(power) or parsed.offset:raise ValueError('Wymagana jednostka '+('pola (np. cm²), a nie długości.' if power==2 else 'długości (np. cm), a nie pola.'))
    return parsed

def polygon_measure(request):
    data=geometry(request.get('points'));scale=unit(request.get('coordinate_unit','cm'),1).factor
    points=data['points'];n=len(points);twice=sum(cross(points[i],points[(i+1)%n]) for i in range(n));area=s.Abs(twice)/2*scale**2;perimeter=sum(s.sqrt(value) for value in data['lengths_squared'])*scale
    independent=sum(s.Abs(cross(sub(points[i],points[0]),sub(points[i+1],points[0])))/2 for i in range(1,n-1))*scale**2
    au=request.get('area_unit','cm²');pu=request.get('perimeter_unit','cm');af,pf=unit(au,2).factor,unit(pu,1).factor
    return {'status':'solved','area':{'exact':str(s.simplify(area/af)),'approx':str(s.N(area/af,10)),'unit':au},'perimeter':{'exact':str(s.simplify(perimeter/pf)),'approx':str(s.N(perimeter/pf,10)),'unit':pu},'verified':s.simplify(area-independent)==0,'explanation':'Obwód jest sumą długości boków. Pole opisuje powierzchnię, więc wymaga jednostki kwadratowej. Wszystkie współrzędne mają wspólną jednostkę wejściową.','method':'exact_geometry_and_dimensional_units','learned_arithmetic':False}

def domain_issue(shape,v):
    if any(value.is_positive is False for value in v.values()):return 'Długości i pole muszą być dodatnie.'
    if shape=='triangle':
        if all(key in v for key in ('a','b','c')):
            a,b,c=[v[key] for key in ('a','b','c')]
            if not(a+b>c and a+c>b and b+c>a):return 'Podane boki nie tworzą trójkąta.'
            if 'h' in v:
                p=(a+b+c)/2
                if s.simplify((a*v['h']/2)**2-p*(p-a)*(p-b)*(p-c))!=0:return 'Wysokość do wskazanej podstawy nie pasuje do trzech boków.'
        if 'h' in v and any(key in v and v['h']>v[key] for key in ('b','c')):return 'Wysokość do boku a nie może być dłuższa od boku b lub c.'
    if shape=='parallelogram' and 'h' in v and 'b' in v and v['h']>v['b']:return 'Wysokość do podstawy a nie może być dłuższa od boku b.'
    if shape=='rhombus' and 'h' in v and 'a' in v and v['h']>v['a']:return 'Wysokość rombu nie może być dłuższa od jego boku.'
    if shape=='trapezoid':
        if 'h' in v and any(key in v and v['h']>v[key] for key in ('c','d')):return 'Wysokość trapezu nie może być większa od jego ramion.'
        if all(key in v for key in ('a','b','c','d')):
            a,b,c,d=[v[key] for key in ('a','b','c','d')];k=a-b
            if k==0:
                if c!=d:return 'Przy równych podstawach trapezu ramiona muszą mieć równe długości.'
            else:
                x=(c*c-d*d+k*k)/(2*k);h2=s.simplify(c*c-x*x)
                if h2<=0:return 'Podane cztery boki nie tworzą niezdegenerowanego trapezu.'
                if 'h' in v and s.simplify(v['h']**2-h2)!=0:return 'Wysokość trapezu nie pasuje do podanych boków.'
    return None

def missing_fields(shape,target,known):
    dependencies={'square':{'area':['a'],'perimeter':['a']},'rectangle':{'area':['a','b'],'perimeter':['a','b']},'triangle':{'area':['a','h'],'perimeter':['a','b','c']},'circle':{'area':['r'],'perimeter':['r']},'parallelogram':{'area':['a','h'],'perimeter':['a','b']},'rhombus':{'area':['a','h'],'perimeter':['a']},'trapezoid':{'area':['a','b','h'],'perimeter':['a','b','c','d']}}
    if shape=='square' and target=='a':return [{'field':'area_or_perimeter','label':'pole albo obwód kwadratu'}]
    fields=dependencies.get(shape,{}).get(target,['area','perimeter'])
    return [{'field':key,'label':FIELDS[key]} for key in fields if key not in known]

def solve_named(request):
    shape=request.get('shape');targets=request.get('targets',['area','perimeter']);givens=request.get('givens',{})
    if shape not in EQUATIONS:raise ValueError('Nieobsługiwana figura.')
    if not isinstance(targets,list) or not targets or len(targets)>2 or len(set(targets))!=len(targets):raise ValueError('Wybierz jedną albo dwie różne szukane wielkości.')
    if not isinstance(givens,dict) or len(givens)>8:raise ValueError('Nieprawidłowe dane figury.')
    variables={key:s.Symbol(key,positive=True) for key in FIELDS};equations=[s.sympify(eq,locals=variables|{'pi':s.pi}) for eq in EQUATIONS[shape]]
    used={key for key,var in variables.items() if any(var in eq.free_symbols for eq in equations)}
    if set(givens)-used or set(targets)-used:raise ValueError('Ta wielkość nie należy do wskazanego modelu figury.')
    values={};conversions=[];issues=[]
    for key,item in givens.items():
        if not isinstance(item,dict):raise ValueError('Nieprawidłowy zapis danej.')
        if str(item.get('value','')).strip()=='':continue
        parsed=unit(item.get('unit',''),2 if key=='area' else 1);value=number(item['value'])*parsed.factor
        if value<=0:raise ValueError(FIELDS[key]+': wartość musi być dodatnia.')
        values[variables[key]]=value;conversions.append({'field':key,'input':str(item['value']),'unit':item['unit'],'canonical':str(value),'canonical_unit':'m²' if key=='area' else 'm'})
    domain=domain_issue(shape,{key:values[var] for key,var in variables.items() if var in values})
    if domain:return {'status':'inconsistent','reason':domain,'results':[],'conversions':conversions}
    reduced=[s.simplify(eq.subs(values)) for eq in equations]
    if any(not eq.free_symbols and eq!=0 for eq in reduced):return {'status':'inconsistent','reason':'Podane wielkości są sprzeczne z zależnościami figury.','results':[],'conversions':conversions}
    candidates=s.solve(reduced,[variables[key] for key in sorted(used) if variables[key] not in values],dict=True)
    if not candidates and all(eq==0 for eq in reduced):candidates=[{}]
    if not candidates:return {'status':'inconsistent','reason':'Nie ma dodatnich wielkości spełniających podane zależności.','results':[],'conversions':conversions}
    output=request.get('output_units',{});results=[]
    if not isinstance(output,dict):raise ValueError('Nieprawidłowy wybór jednostek wyniku.')
    for target in targets:
        if variables[target] in values:
            issues.append({'field':target,'message':'Ta szukana wielkość jest już podana: '+FIELDS[target]+'. Wskaż rzeczywistą niewiadomą.'});continue
        solutions=[];power=2 if target=='area' else 1;out=output.get(target,'m²' if power==2 else 'm');factor=unit(out,power).factor
        for candidate in candidates:
            mapping=values|candidate;value=s.simplify(candidate.get(variables[target],variables[target]).subs(mapping))
            if value.free_symbols or value.is_real is False or value.is_positive is False:continue
            resolved={key:s.simplify(var.subs(mapping)) for key,var in variables.items() if key in used}
            if domain_issue(shape,{key:v for key,v in resolved.items() if not v.free_symbols}):continue
            checks=[s.simplify(eq.subs(mapping)) for eq in equations]
            if any(check!=0 for check in checks):continue
            exact=s.simplify(value/factor)
            if str(exact) not in [row['exact'] for row in solutions]:solutions.append({'exact':str(exact),'approx':str(s.N(exact,10)),'unit':out,'verified':True})
        if not solutions:
            missing=missing_fields(shape,target,{key for key,var in variables.items() if var in values})
            issues.append({'field':target,'message':'Nie można jednoznacznie wyznaczyć: '+FIELDS[target]+'. Uzupełnij odpowiednie dane figury.','missing':missing})
        else:results.append({'target':target,'label':FIELDS[target],'solutions':solutions})
    return {'status':'needs_clarification' if issues else 'ambiguous' if any(len(r['solutions'])>1 for r in results) else 'solved','shape':shape,'equations':[str(eq)+' = 0' for eq in equations],'conversions':conversions,'results':results,'issues':issues,'verified':not issues and bool(results),'method':'explicit_named_quantities_and_exact_solver','learned_arithmetic':False}

def run(request):
    if request.get('action')=='geometry_measure':return polygon_measure(request)
    return solve_named(request)
