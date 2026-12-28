"""Typed relation models, exact conversions and domain-checked solutions."""
import re
import sympy as s
from physical_units import typed_factor, UnitError
from sympy.solvers.solveset import NonlinearError

# Units are factors to a canonical unit; currencies are never exchanged implicitly.
UNITS={
 'length':{'mm':s.Rational(1,1000),'cm':s.Rational(1,100),'dm':s.Rational(1,10),'m':s.S.One,'km':s.Integer(1000)},
 'area':{'mm²':s.Rational(1,10**6),'cm²':s.Rational(1,10**4),'dm²':s.Rational(1,100),'m²':s.S.One,'ha':s.Integer(10000),'km²':s.Integer(10**6)},
 'volume':{'mm³':s.Rational(1,10**9),'cm³':s.Rational(1,10**6),'ml':s.Rational(1,10**6),'dm³':s.Rational(1,1000),'l':s.Rational(1,1000),'m³':s.S.One},
 'time':{'s':s.S.One,'min':s.Integer(60),'h':s.Integer(3600),'d':s.Integer(86400)},
 'speed':{'m/s':s.S.One,'km/h':s.Rational(5,18),'cm/s':s.Rational(1,100)},
 'mass':{'mg':s.Rational(1,10**6),'g':s.Rational(1,1000),'kg':s.S.One,'t':s.Integer(1000)},
 'density':{'kg/m³':s.S.One,'g/cm³':s.Integer(1000),'kg/l':s.Integer(1000)},
 'flow':{'l/min':s.Rational(1,60000),'l/s':s.Rational(1,1000),'m³/h':s.Rational(1,3600)},
 'count':{'szt.':s.S.One,'tuzin':s.Integer(12)},
 'rate':{'%':s.Rational(1,100),'ułamek':s.S.One,'1':s.S.One},
 'scalar':{'1':s.S.One},
 'money':{'PLN':s.S.One,'gr':s.Rational(1,100),'EUR':s.S.One,'USD':s.S.One},
}
BASE={'length':'m','area':'m²','volume':'m³','time':'s','speed':'m/s','mass':'kg','density':'kg/m³','flow':'m³/s','count':'szt.','rate':'1','scalar':'1','money':'PLN'}

def field(label,en,kind,positive=False,integer=False):return {'label':label,'en':en,'kind':kind,'positive':positive,'integer':integer}

def model(label,en,fields,equations,defaults):return {'label':label,'en':en,'fields':fields,'equations':equations,'defaults':defaults}

MODELS={
 'molar_mass':model('Chemia: masa i liczba moli','Chemistry: mass and amount',{'mass':field('Masa substancji','Substance mass','mass'),'amount':field('Liczba moli','Amount of substance','amount'),'molar_mass':field('Masa molowa','Molar mass','molar_mass',True)},['mass-amount*molar_mass'],{'mass':['18','g'],'molar_mass':['18','g/mol']}),
 'concentration':model('Chemia: stężenie molowe','Chemistry: amount concentration',{'amount':field('Liczba moli','Amount of substance','amount'),'concentration':field('Stężenie molowe','Amount concentration','concentration'),'volume':field('Objętość roztworu','Solution volume','volume',True)},['amount-concentration*volume'],{'amount':['100','mmol'],'volume':['500','ml']}),
 'dilution':model('Chemia: rozcieńczanie','Chemistry: dilution',{'c1':field('Stężenie początkowe','Initial concentration','concentration'),'v1':field('Objętość początkowa','Initial volume','volume',True),'c2':field('Stężenie końcowe','Final concentration','concentration'),'v2':field('Objętość końcowa','Final volume','volume',True)},['c1*v1-c2*v2'],{'c1':['2','mol/l'],'v1':['100','ml'],'v2':['500','ml']}),
 'molality':model('Chemia: molalność','Chemistry: molality',{'amount':field('Liczba moli substancji rozpuszczonej','Solute amount','amount'),'solvent_mass':field('Masa rozpuszczalnika','Solvent mass','mass',True),'molality':field('Molalność','Molality','molality')},['amount-molality*solvent_mass'],{'amount':['100','mmol'],'solvent_mass':['500','g']}),
 'purchase':model('Zakup z opłatą','Purchase with a fee',{'n':field('Liczba przedmiotów','Item count','count',integer=True),'price':field('Cena jednej sztuki','Price per item','money'),'fee':field('Opłata dodatkowa','Additional fee','money'),'total':field('Koszt łączny','Total cost','money')},['total-n*price-fee'],{'n':['5','szt.'],'fee':['0','PLN'],'total':['60','PLN']}),
 'containers':model('Jednakowe pojemniki','Identical containers',{'n':field('Liczba pojemników','Container count','count',integer=True),'each':field('Pojemność jednego','Capacity of one','volume',True),'total':field('Objętość łączna','Total volume','volume')},['total-n*each'],{'n':['6','szt.'],'total':['15','l']}),
 'tiles':model('Płytki i powierzchnia','Tiles and surface area',{'n':field('Liczba płytek','Tile count','count',integer=True),'each':field('Pole jednej płytki','Area of one tile','area',True),'total':field('Pole łączne','Total area','area')},['total-n*each'],{'n':['20','szt.'],'each':['2500','cm²']}),
 'rectangle':model('Prostokąt: pole i obwód','Rectangle: area and perimeter',{'a':field('Bok a','Side a','length',True),'b':field('Bok b','Side b','length',True),'area':field('Pole','Area','area',True),'perimeter':field('Obwód','Perimeter','length',True)},['area-a*b','perimeter-2*(a+b)'],{'a':['8','cm'],'area':['48','cm²']}),
 'rectangle_difference':model('Prostokąt: pole i różnica boków','Rectangle: area and side difference',{'a':field('Dłuższy bok a','Longer side a','length',True),'b':field('Krótszy bok b','Shorter side b','length',True),'area':field('Pole','Area','area',True),'difference':field('Różnica a − b','Difference a − b','length')},['area-a*b','a-b-difference'],{'area':['48','cm²'],'difference':['2','cm']}),
 'triangle':model('Trójkąt: podstawa i wysokość','Triangle: base and height',{'base':field('Podstawa','Base','length',True),'height':field('Wysokość','Height','length',True),'area':field('Pole','Area','area',True)},['2*area-base*height'],{'base':['8','cm'],'height':['50','mm']}),
 'circle':model('Koło: pole i obwód','Circle: area and circumference',{'radius':field('Promień','Radius','length',True),'area':field('Pole','Area','area',True),'perimeter':field('Obwód','Circumference','length',True)},['area-pi*radius**2','perimeter-2*pi*radius'],{'radius':['10','cm']}),
 'box':model('Prostopadłościan','Rectangular box',{'a':field('Długość','Length','length',True),'b':field('Szerokość','Width','length',True),'c':field('Wysokość','Height','length',True),'volume':field('Objętość','Volume','volume',True)},['volume-a*b*c'],{'a':['20','cm'],'b':['10','cm'],'volume':['8','l']}),
 'cube':model('Sześcian','Cube',{'a':field('Krawędź','Edge length','length',True),'volume':field('Objętość','Volume','volume',True),'surface':field('Pole powierzchni','Surface area','area',True)},['volume-a**3','surface-6*a**2'],{'volume':['8','l']}),
 'cylinder':model('Walec','Cylinder',{'radius':field('Promień','Radius','length',True),'height':field('Wysokość','Height','length',True),'volume':field('Objętość','Volume','volume',True)},['volume-pi*radius**2*height'],{'radius':['10','cm'],'height':['20','cm']}),
 'motion':model('Ruch jednostajny','Uniform motion',{'distance':field('Droga','Distance','length'),'speed':field('Prędkość','Speed','speed'),'time':field('Czas','Time','time')},['distance-speed*time'],{'distance':['120','km'],'time':['2','h']}),
 'density':model('Masa, gęstość i objętość','Mass, density and volume',{'mass':field('Masa','Mass','mass'),'density':field('Gęstość','Density','density',True),'volume':field('Objętość','Volume','volume')},['mass-density*volume'],{'density':['1','g/cm³'],'volume':['2','l']}),
 'flow':model('Przepływ i napełnianie','Flow and filling',{'volume':field('Objętość','Volume','volume'),'flow':field('Przepływ','Flow rate','flow',True),'time':field('Czas','Time','time')},['volume-flow*time'],{'volume':['120','l'],'flow':['10','l/min']}),
 'sum':model('Suma dwóch wielkości','Sum of two quantities',{'a':field('Pierwsza wielkość','First quantity','quantity'),'b':field('Druga wielkość','Second quantity','quantity'),'total':field('Suma','Sum','quantity')},['total-a-b'],{'a':['2','kg'],'total':['3500','g']}),
 'ratio':model('Suma i proporcja','Sum and ratio',{'a':field('Pierwsza wielkość','First quantity','quantity'),'b':field('Druga wielkość','Second quantity','quantity'),'total':field('Suma','Sum','quantity'),'ratio':field('Mnożnik a / b','Ratio a / b','scalar',True)},['total-a-b','a-ratio*b'],{'total':['30','l'],'ratio':['2','1']}),
 'discount':model('Cena po rabacie','Price after discount',{'before':field('Cena przed rabatem','Price before discount','money'),'rate':field('Rabat','Discount','rate'),'after':field('Cena po rabacie','Price after discount','money')},['after-before*(1-rate)'],{'before':['200','PLN'],'rate':['15','%']}),
}
BASE.update({'amount':'mol','concentration':'mol/m³','molar_mass':'kg/mol','molality':'mol/kg'})

def number(value):
    if isinstance(value,bool) or not re.fullmatch(r'-?\d{1,12}(?:[.,]\d{1,9}|/\d{1,12})?',str(value).strip()):raise ValueError('Podaj liczbę lub ułamek, np. 2/3.')
    value=s.Rational(str(value).strip().replace(',','.'))
    if not value.is_finite:raise ValueError('Mianownik nie może być zerem.')
    return value

def schema(model_id,quantity_kind='mass'):
    if model_id not in MODELS:raise ValueError('Nieznany model zależności.')
    if quantity_kind not in ('length','area','volume','time','mass','count','money','scalar'):raise ValueError('Nieznany rodzaj wielkości.')
    original=MODELS[model_id]
    return original|{'fields':{key:value|{'kind':quantity_kind if value['kind']=='quantity' else value['kind']} for key,value in original['fields'].items()}}

def allowed(value,spec):
    if value.is_real is not True or value.is_finite is not True:return False
    if (value>0 if spec['positive'] else value>=0)!=s.true:return False
    if (spec['integer'] or spec['kind']=='count') and value.is_integer is not True:return False
    if spec['kind']=='rate' and value>1:return False
    return True

def solve_relation(request):
    spec=schema(request.get('model'),request.get('quantity_kind','mass'));fields=spec['fields'];target=request.get('target')
    if target not in fields:raise ValueError('Wybierz szukaną wielkość.')
    givens=request.get('givens',{})
    if not isinstance(givens,dict) or set(givens)-set(fields):raise ValueError('Nieprawidłowe pola danych.')
    variables={name:s.Symbol(name,real=True) for name in fields}
    # Only developer-owned equations are parsed, never a user expression.
    equations=[s.sympify(eq,locals=variables|{'pi':s.pi}) for eq in spec['equations']]
    base={'task':'relations','model':request['model'],'target':target,'equations':[str(eq)+' = 0' for eq in equations],
          'method':'typed_relations_and_exact_units','learned_inference':False,'conversions':[],'issues':[]}
    base['matrix']={'jacobian':[[str(v) for v in row] for row in s.Matrix(equations).jacobian(list(variables.values())).tolist()],'columns':[{'id':key,'label':spec['label']} for key,spec in fields.items()],'rows':[[int(var in eq.free_symbols) for var in variables.values()] for eq in equations]}
    try:
        a,b=s.linear_eq_to_matrix(equations,list(variables.values()))
        base['matrix'].update({'type':'linear','A':[[str(v) for v in row] for row in a.tolist()],'b':[str(v) for v in b]})
    except NonlinearError:
        base['matrix']['type']='nonlinear'
    converted={};currencies=set()
    for key,item in givens.items():
        if not isinstance(item,dict):raise ValueError('Nieprawidłowy zapis danej.')
        if str(item.get('value','')).strip()=='':continue
        if key==target:base['issues'].append({'field':key,'code':'target_has_value'});continue
        kind=fields[key]['kind'];unit=item.get('unit')
        try:factor=typed_factor(unit,kind,UNITS)
        except UnitError as error:base['issues'].append({'field':key,'label':fields[key]['label'],'input':unit,'value':str(item['value']),'code':'wrong_unit','message':str(error),'suggestions':error.suggestions});continue
        try:value=number(item['value'])*factor
        except (ValueError,TypeError,ZeroDivisionError):base['issues'].append({'field':key,'label':fields[key]['label'],'input':str(item['value']),'code':'invalid_number'});continue
        if not allowed(value,fields[key]):base['issues'].append({'field':key,'label':fields[key]['label'],'input':str(item['value']),'code':'invalid_domain'});continue
        if kind=='money':currencies.add('PLN' if unit in ('PLN','gr') else unit)
        converted[variables[key]]=value
        base['conversions'].append({'field':key,'input':str(item['value']),'unit':unit,'canonical':str(value),'canonical_unit':('PLN' if unit=='gr' else unit) if kind=='money' else BASE[kind]})
    output_unit=request.get('output_unit')
    try:output_factor=typed_factor(output_unit,fields[target]['kind'],UNITS)
    except UnitError as error:base['issues'].append({'field':'output_unit','label':fields[target]['label'],'input':output_unit,'code':'wrong_unit','message':str(error),'suggestions':error.suggestions})
    if fields[target]['kind']=='money' and output_unit in UNITS['money']:currencies.add('PLN' if output_unit in ('PLN','gr') else output_unit)
    if len(currencies)>1:base['issues'].append({'field':'currency','code':'mixed_currency'})
    if base['issues']:return base|{'status':'invalid_input','solutions':[]}
    reduced=[s.simplify(eq.subs(converted)) for eq in equations]
    if any(not eq.free_symbols and eq!=0 for eq in reduced):return base|{'status':'inconsistent','solutions':[]}
    unknowns=[v for v in variables.values() if v not in converted]
    candidates=s.solve(reduced,unknowns,dict=True)
    valid=[];branches=[];rejected=0;incomplete=False
    for solution in candidates:
        expanded={**converted,**solution}
        target_value=s.simplify(solution.get(variables[target],variables[target]).subs(expanded))
        if target_value.free_symbols:incomplete=True;continue
        bad=False
        for name,var in variables.items():
            value=s.simplify(expanded.get(var,var).subs(expanded))
            if not value.free_symbols and not allowed(value,fields[name]):bad=True;break
        if bad:rejected+=1;continue
        if any(s.simplify(expanded.get(var,var).subs(expanded)).free_symbols for var in variables.values()):incomplete=True;continue
        if request['model']=='dilution' and (expanded[variables['v2']]<expanded[variables['v1']] or expanded[variables['c2']]>expanded[variables['c1']]):rejected+=1;continue
        checks=[s.simplify(eq.subs(expanded)) for eq in equations]
        if any(value!=0 for value in checks):incomplete=True;continue
        branches.append([str(s.simplify(expanded[var].subs(expanded))) for var in variables.values()])
        result=s.simplify(target_value/output_factor)
        if not any(s.simplify(result-s.sympify(v['exact']))==0 for v in valid):
            valid.append({'exact':str(result),'approx':str(s.N(result,12)),'unit':output_unit,
                'values':{name:str(s.simplify(expanded[var])) for name,var in variables.items() if var in expanded},'residuals':[str(v) for v in checks]})
    if not valid:
        status='needs_input' if incomplete or not candidates and not any(eq!=0 for eq in reduced) else 'inconsistent'
        if candidates and all(any(v.free_symbols for v in row.values()) for row in candidates):status='needs_input'
        return base|{'status':status,'solutions':[],'rejected':rejected,'missing':[{'field':name,'label':fields[name]['label'],'kind':fields[name]['kind']} for name,var in variables.items() if var in unknowns and name!=target]}
    return base|{'status':'ambiguous' if len(valid)>1 else 'solved','solutions':valid,'rejected':rejected,'verified':True,'solution_matrix':{'columns':[{'id':name,'label':fields[name]['label'],'unit':next(iter(currencies)) if fields[name]['kind']=='money' and currencies else BASE[fields[name]['kind']]} for name in variables],'rows':branches},
        'scope':'Model wybrany przez użytkownika; dokładne przeliczenie jednostek i sprawdzenie równań oraz dziedzin. Nie interpretacja dowolnego tekstu.'}
