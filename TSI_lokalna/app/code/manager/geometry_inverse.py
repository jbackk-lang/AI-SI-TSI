"""Positive-domain inverse geometry and bounded step-by-step equation checking."""
import ast,re
import sympy as s
from geometry_teacher import SHAPES,SYMS,UNITS,GOALS
from geometry_measurements import unit as physical_unit


def expression(text,names=None):
    text=str(text).strip().replace('π','pi').replace('²','**2').replace('³','**3').replace('^','**').replace('−','-').replace('×','*').replace('÷','/').replace(',','.')
    if not 1<=len(text)<=180:raise ValueError('Wpisz wyrażenie do 180 znaków / Use at most 180 characters.')
    try:tree=ast.parse(text,mode='eval')
    except SyntaxError:raise ValueError('Nieprawidłowy zapis wyrażenia / Invalid expression.') from None
    if sum(1 for _ in ast.walk(tree))>80:raise ValueError('Zbyt rozbudowany zapis / Expression is too complex.')
    names={'pi':s.pi,'e':s.E,'E':s.E,**(names or {})};restrictions=[]
    def bounded(value):
        for atom in value.atoms(s.Rational):
            if int(atom.p).bit_length()>512 or int(atom.q).bit_length()>512:
                raise ValueError('Zbyt duże liczby pośrednie / Intermediate numbers are too large.')
        if any(power.base.free_symbols and power.exp.is_number and abs(power.exp)>6 for power in value.atoms(s.Pow)):
            raise ValueError('Obsługiwany stopień do 6 / Supported degree is at most 6.')
        return value
    def read(node):
        if isinstance(node,ast.Constant) and type(node.value) in (int,float):
            value=s.Rational(str(node.value))
            if abs(value)>10**12 or len(str(node.value))>24:raise ValueError('Liczba poza zakresem / Number outside supported range.')
            return value
        if isinstance(node,ast.Name) and node.id in names:return names[node.id]
        if isinstance(node,ast.UnaryOp) and isinstance(node.op,(ast.UAdd,ast.USub)):
            value=read(node.operand);return -value if isinstance(node.op,ast.USub) else value
        if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id=='sqrt' and len(node.args)==1 and not node.keywords:
            radicand=read(node.args[0])
            if radicand.is_negative is True:raise ValueError('Pierwiastek z liczby ujemnej / Square root of a negative number.')
            restrictions.append(s.Ge(radicand,0,evaluate=False))
            return s.sqrt(radicand)
        if isinstance(node,ast.BinOp):
            a,b=read(node.left),read(node.right)
            if isinstance(node.op,ast.Add):return bounded(a+b)
            if isinstance(node.op,ast.Sub):return bounded(a-b)
            if isinstance(node.op,ast.Mult):return bounded(a*b)
            if isinstance(node.op,ast.Div):
                restrictions.append(b)
                if b==0:raise ValueError('Dzielenie przez zero / Division by zero.')
                return bounded(a/b)
            if isinstance(node.op,ast.Pow) and b.is_Integer and abs(b)<=6:
                if b<0:restrictions.append(a)
                return bounded(a**b)
        raise ValueError('Użyj liczb, nazw danych, + − * / ^ i sqrt / Use numbers, data names, arithmetic and sqrt.')
    result=read(tree.body)
    if result.has(s.zoo,s.nan,s.oo,-s.oo) or result.is_real is False:raise ValueError('Wyrażenie nie jest rzeczywiste i skończone / Expression is not finite and real.')
    return result,restrictions


def positive(value):
    return value.is_real is True and value.is_positive is True and value.is_finite is True


def problem(request):
    shape=request.get('shape');goal=request.get('goal');base=request.get('unit','cm');unknown=request.get('unknown')
    if shape not in SHAPES or goal not in SHAPES[shape][3] or base not in UNITS:raise ValueError('Wybierz figurę, cel i jednostkę / Select shape, goal and unit.')
    formula=SHAPES[shape][3][goal];fields=sorted(str(v) for v in formula.free_symbols)
    if unknown not in fields:raise ValueError('Wybierz niewiadomą występującą we wzorze / Select an unknown present in the formula.')
    data=request.get('data',{})
    if not isinstance(data,dict) or set(data)-set(fields):raise ValueError('Nieobsługiwane dodatkowe dane / Unsupported extra data.')
    if unknown in data:raise ValueError('Nie wpisuj wartości szukanej niewiadomej / Do not supply the unknown value.')
    missing=[key for key in fields if key!=unknown and (key not in data or data[key] in ('',None))]
    known=request.get('known_result')
    if not isinstance(known,dict) or known.get('value') in ('',None):missing.append(goal)
    if missing:return {'status':'needs_data','missing':missing,'message':('Supply: ' if request.get('language')=='en' else 'Uzupełnij wartości: ')+', '.join(missing)}
    values={};given=[]
    for key,row in data.items():
        u=row.get('unit',base) if isinstance(row,dict) else base
        if u not in UNITS:raise ValueError('Wymagana jednostka długości / A length unit is required.')
        value,_=expression(row.get('value') if isinstance(row,dict) else row)
        if not positive(value) or value>10**9:raise ValueError('Długość musi być dodatnia / Length must be positive.')
        values[SYMS[key]]=s.simplify(value*UNITS[u]/UNITS[base])
        given.append({'symbol':key,'value':str(value),'unit':u,'converted':str(values[SYMS[key]])})
    power=GOALS[goal][2];default=base+{1:'',2:'²',3:'³'}[power]
    parsed=physical_unit(known.get('unit',default),power)
    value,_=expression(known['value'])
    if not positive(value) or value>10**12:raise ValueError('Znana wielkość musi być dodatnia / The known quantity must be positive.')
    measured=s.simplify(value*s.Rational(str(parsed.factor))/UNITS[base]**power)
    known={**known,'unit':known.get('unit',default)}
    return dict(shape=shape,goal=goal,base=base,unknown=unknown,variable=SYMS[unknown],formula=formula,values=values,given=given,measured=measured,known=known,request=request)


def valid_domain(p,value):
    if not positive(value) or value>10**9:return False
    # Use the existing geometry domain checks, including irrational candidates.
    from geometry_teacher import A,B,C,D,H,model_dimensions_valid
    values={**p['values'],p['variable']:value};shape=p['shape'];goal=p['goal']
    if not model_dimensions_valid(shape,values):return False
    if shape=='triangle' and goal=='perimeter':
        a,b,c=(values[k] for k in (A,B,C))
        if not all(x+y>z for x,y,z in [(a,b,c),(a,c,b),(b,c,a)]):return False
    if shape=='rhombus' and goal=='area' and values[H]>values[A]:return False
    if shape=='trapezoid' and goal=='perimeter':
        a,b,c,d=(values[k] for k in (A,B,C,D));delta=s.Abs(a-b)
        if (delta==0 and c!=d) or (delta!=0 and not s.Abs(c-d)<delta<c+d):return False
    return True


def roots(residual,variable,restrictions=()):
    result=s.solveset(residual,variable,domain=s.Interval.open(0,s.oo))
    if result is s.EmptySet:return []
    if not isinstance(result,s.FiniteSet):return None
    return [s.simplify(v) for v in result if positive(v) and allowed(restrictions,variable,v)]

def allowed(restrictions,variable,value):
    for condition in restrictions:
        at=s.simplify(condition.subs(variable,value))
        if getattr(condition,'is_Relational',False):
            if at is not s.true:return False
        elif at==0:return False
    return True


def inverse(request):
    p=problem(request)
    if p.get('status'):return p
    en=request.get('language')=='en';t=lambda pl,eng:eng if en else pl
    equation=s.simplify(p['formula'].subs(p['values'])-p['measured'])
    candidates=roots(equation,p['variable'])
    if candidates is None:return {'status':'needs_clarification','message':t('Nie uzyskano skończonego zestawu rozwiązań.','A finite solution set could not be obtained.')}
    candidates=[v for v in candidates if valid_domain(p,v) and s.simplify(equation.subs(p['variable'],v))==0]
    if len(candidates)!=1:return {'status':'no_solution' if not candidates else 'needs_clarification','message':t('Brak jednoznacznego dodatniego rozwiązania zgodnego z geometrią.','No unique positive solution satisfies the geometry.'),'solutions':[str(v) for v in candidates]}
    value=candidates[0];variable=p['unknown'];given=p['given']+[{'symbol':p['goal'],'value':str(p['known']['value']),'unit':p['known'].get('unit',p['base']),'converted':str(p['measured'])}]
    response={'status':'solved','shape':p['shape'],'goal':p['goal'],'unknown':variable,'dimension':SHAPES[p['shape']][2],'formula':str(p['formula']),'formula_mathml':s.printing.mathml(s.Eq(p['formula'],p['measured']),printer='presentation'),'result_mathml':s.printing.mathml(value,printer='presentation'),'exact':str(value),'approx':str(s.N(value,10)),'unit':p['base'],'given':given,'steps':[t('Ujednolić jednostki danych.','Unify the input units.'),t('Zapisać zależność: ','Write the relation: ')+str(p['formula'])+' = '+str(p['measured']),t('Podstawić znane długości: ','Substitute known lengths: ')+', '.join(str(k)+'='+str(v) for k,v in p['values'].items()),t('Wyznaczyć dodatnią niewiadomą ','Solve for the positive unknown ')+variable+'.',t('Podstawić wynik do początkowego wzoru i sprawdzić warunki geometryczne.','Substitute into the original formula and check geometric conditions.')],'hints':[t('Szukamy długości ','We are finding a length: ')+variable+t(', a nie znanego pola lub objętości.','; the area or volume is already known.'),t('Zapisz wzór i najpierw przelicz jednostki.','Write the formula and convert units first.'),str(p['formula'])+' = '+str(p['measured'])],'verified':True,'verification':'positive_solution_substitution_and_geometric_domain','drawing':{'shape':p['shape'],'schematic':True,'unknown':variable},'question':t('Jak sprawdzisz otrzymaną długość?','How will you verify the length?')}
    if p['shape']=='square_pyramid' and p['goal']=='volume':
        from geometry_teacher import pyramid_comparison
        response['comparison']=pyramid_comparison(p['measured'],p['base'],en)
    if request.get('student_answer') not in (None,''):
        answer,_=expression(request['student_answer']);correct=not answer.free_symbols and (s.simplify(answer-value)==0 or abs(float(answer-value))<=1e-6*abs(float(value)))
        response['student']={'correct':bool(correct),'feedback':t('Wynik zgodny z równaniem i geometrią.','The answer agrees with the equation and geometry.') if correct else t('Jeszcze nie. Sprawdź jednostki i działanie odwrotne.','Not yet. Check units and the inverse operation.')}
    if request.get('mode')=='advanced':
        from geometry_teacher import audit_result
        response['tsi']=audit_result(p['shape'],variable,value,en)
    return response


def audit_steps(request):
    en=request.get('language')=='en';t=lambda pl,eng:eng if en else pl
    p=problem(request)
    if p.get('status'):return p
    text=request.get('student_steps','')
    if not isinstance(text,str) or len(text)>2200:raise ValueError('Najwyżej 2200 znaków / At most 2200 characters.')
    lines=[(index,line.strip()) for index,line in enumerate(text.splitlines(),1) if line.strip()]
    if not 1<=len(lines)<=12:raise ValueError('Wpisz 1–12 równań, po jednym w wierszu / Enter 1–12 equations, one per line.')
    solved=inverse({**request,'mode':'standard','student_answer':''})
    if solved['status']!='solved':return solved
    expected,_=expression(solved['exact']);variable=p['variable']
    aliases={**{str(k):v for k,v in p['values'].items()},p['unknown']:variable,'x':variable}
    for key in ('V','P','S','A',p['goal']):aliases[key]=p['measured']
    reports=[];completed=False
    for index,line in lines:
        feedback=None;completed=False
        try:
            if line.count('=')!=1:raise ValueError(t('Wpisz jedno równanie w wierszu.','Enter one equation per line.'))
            left,right=line.split('=');a,da=expression(left,aliases);b,db=expression(right,aliases);restrictions=da+db
            if not allowed(restrictions,variable,expected):
                feedback=t('Naruszono dziedzinę: sprawdź dzielenie przez zero lub pierwiastek z liczby ujemnej.','The domain was violated: check division by zero or the square root of a negative value.')
            elif not (a-b).has(variable):
                if s.simplify(a-b)!=0:feedback=t('Rachunek w tym wierszu jest niezgodny.','The calculation in this line is incorrect.')
            else:
                candidates=roots(s.simplify(a-b),variable,restrictions)
                if candidates is None:feedback=t('Ten krok nie wyznacza tego samego skończonego zbioru rozwiązań.','This step does not define the same finite solution set.')
                else:
                    candidates=[v for v in candidates if valid_domain(p,v)]
                    if len(candidates)!=1 or s.simplify(candidates[0]-expected)!=0:
                        feedback=t('Zmienił się zbiór dodatnich rozwiązań. Sprawdź znak lub działanie wykonane po obu stronach.','The positive solution set changed. Check the sign and the operation applied to both sides.')
                    completed=(a==variable and not b.has(variable)) or (b==variable and not a.has(variable))
        except (ValueError,SyntaxError,TypeError,NotImplementedError) as error:feedback=str(error)
        reports.append({'line':index,'text':line,'correct':feedback is None,'feedback':feedback or t('Krok zgodny z danymi i warunkami geometrycznymi.','The step agrees with the data and geometric conditions.')})
        if feedback:return {'status':'checked','correct':False,'first_error':index,'steps':reports,'message':t('Popraw najpierw wiersz ','First correct line ')+str(index)+'.','completed':False}
    return {'status':'checked','correct':True,'first_error':None,'steps':reports,'completed':bool(completed),'message':t('Kroki są poprawne.','The steps are correct.') if completed else t('Dotychczasowe kroki są poprawne. Teraz wyizoluj niewiadomą.','The steps so far are correct. Now isolate the unknown.'),'domain':t('Dodatnie długości i warunki wybranej figury.','Positive lengths and the selected shape conditions.')}
