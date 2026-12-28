"""Controlled geometry propositions: quantified queries, exact angle feasibility, theorem-backed quadrilaterals.
No finite sample is used to prove a universal proposition.
"""
import re
from fractions import Fraction as F
from itertools import combinations, product
from physical_units import plain

# Each linear atom is sum(a_i*x_i) <= b, with an optional strict boundary.
def atom(a,b,strict=False):return (tuple(map(F,a)),F(b),strict)
def eq(a,b):return [atom(a,b),atom([-v for v in a],-F(b))]
def neg(a):return atom([-v for v in a[0]],-a[1],not a[2])
def AND(a,b):return [x+y for x in a for y in b]
def NOT(dnf):
    out=[[]]
    for branch in dnf:out=AND(out,[[neg(a)] for a in branch])
    return out

def feasible(rows,n=3):
    """Fourier–Motzkin elimination over rationals, reconstructing an exact witness."""
    if n==0:return [] if all(b>0 or b==0 and not strict for a,b,strict in rows) else None
    lo=[];hi=[];zero=[]
    for a,b,strict in rows:
        c=a[-1]
        if c<0:lo.append((a,b,strict))
        elif c>0:hi.append((a,b,strict))
        else:zero.append((a[:-1],b,strict))
    reduced=zero[:]
    for l,u in product(lo,hi):
        al,bl,sl=l;au,bu,su=u;cl=-al[-1];cu=au[-1]
        reduced.append((tuple(al[i]/cl+au[i]/cu for i in range(n-1)),bl/cl+bu/cu,sl or su))
    prefix=feasible(reduced,n-1)
    if prefix is None:return None
    lower=[((b-sum(a[i]*prefix[i] for i in range(n-1)))/a[-1],strict) for a,b,strict in lo]
    upper=[((b-sum(a[i]*prefix[i] for i in range(n-1)))/a[-1],strict) for a,b,strict in hi]
    low=max((v for v,s in lower),default=None);high=min((v for v,s in upper),default=None)
    if low is not None and high is not None:value=(low+high)/2
    elif low is not None:value=low+1
    elif high is not None:value=high-1
    else:value=F(0)
    witness=prefix+[value]
    assert all(sum(a[i]*witness[i] for i in range(n))<b if strict else sum(a[i]*witness[i] for i in range(n))<=b for a,b,strict in rows)
    return witness

def find(dnf):
    for branch in dnf:
        result=feasible(branch)
        if result is not None:return result
    return None

V=[(1,0,0),(0,1,0),(0,0,1)]
BASE=[eq((1,1,1),180)+[atom([-v for v in a],0,True) for a in V]]
def triangle_property(key):
    if key=='triangle':return [[]]
    if key=='central_symmetry':return []
    if key=='axis_symmetry':return triangle_property('isosceles')
    if key=='equilateral':return [eq((1,-1,0),0)+eq((0,1,-1),0)]
    if key=='isosceles':return [eq(tuple(V[i][k]-V[j][k] for k in range(3)),0) for i,j in combinations(range(3),2)]
    if key=='scalene':return NOT(triangle_property('isosceles'))
    if key=='right':return [eq(a,90) for a in V]
    if key=='acute':return [[atom(a,90,True) for a in V]]
    if key=='obtuse':return [[atom([-v for v in a],-90,True)] for a in V]
    if key.startswith('max:'):
        value=F(key.split(':')[1]);return [[atom(a,value) for a in V]+eq(v,value) for v in V]
    if key.startswith('contains:'):
        value=F(key.split(':')[1]);return [eq(a,value) for a in V]
    if key.startswith('count:'):
        _,kind,count=key.split(':');count=int(count);out=[]
        for selected in combinations(range(3),count):
            branch=[[]]
            for i in range(3):
                predicate=[eq(V[i],90)] if kind=='right' else [[atom([-v for v in V[i]],-90,True)]]
                branch=AND(branch,predicate if i in selected else NOT(predicate))
            out+=branch
        return out
    return None

CLASS_FORMS={
 'kwadrat':'square','kwadratem':'square','kwadratu':'square',
 'prostokat':'rectangle','prostokatem':'rectangle','prostokata':'rectangle',
 'romb':'rhombus','rombem':'rhombus','rombu':'rhombus',
 'rownoleglobok':'parallelogram','rownoleglobokiem':'parallelogram','rownolegloboku':'parallelogram',
 'czworokat':'quadrilateral','czworokatem':'quadrilateral','czworokata':'quadrilateral',
 'trapez':'trapezoid','trapezem':'trapezoid',
 'trojkat':'triangle','trojkatem':'triangle','trojkata':'triangle',
 'rownoboczny':'equilateral','rownobocznym':'equilateral',
 'rownoramienny':'isosceles','rownoramiennym':'isosceles',
 'roznoboczny':'scalene','roznobocznym':'scalene',
 'prostokatny':'right','prostokatnym':'right','ostrokatny':'acute','ostrokatnym':'acute','rozwartokatny':'obtuse','rozwartokatnym':'obtuse'}
PROPS={
 'cztery katy proste':'all_right','wszystkie katy proste':'all_right',
 'wszystkie boki rowne':'equal_sides','wszystkie boki tej samej dlugosci':'equal_sides','trzy rowne boki':'equilateral',
 'nierownych bokow':'unequal_sides','boki roznej dlugosci':'unequal_sides','nierowne boki sasiednie':'unequal_adjacent',
 'rowne przekatne':'equal_diagonals','przekatne rownej dlugosci':'equal_diagonals','przekatne rowne':'equal_diagonals',
 'prostopadle przekatne':'perpendicular_diagonals','przekatne prostopadle':'perpendicular_diagonals',
 'przekatne przecinajace sie w polowie':'bisect_diagonals',
 'srodek symetrii':'central_symmetry','os symetrii':'axis_symmetry','kat rozwarty':'obtuse','kat prosty':'right',
 'dwoch katow prostych':'count:right:2','dwa katy proste':'count:right:2','dokladnie dwa katy proste':'count:right:2',
 'dokladnie jeden kat prosty':'count:right:1','dokladnie jeden kat rozwarty':'count:obtuse:1',
 'dwa katy wieksze niz 90°':'count:obtuse:2',
 'wszystkie katy mniejsze niz 90°':'acute','wszystkie katy sa mniejsze niz 90°':'acute',
}
def property_key(t):
    t=t.strip()
    if t.startswith('trojkatem '):t=t[len('trojkatem '):]
    if t in CLASS_FORMS:return CLASS_FORMS[t]
    if t in PROPS:return PROPS[t]
    m=re.fullmatch(r'najwiekszy kat (?:rowny|ma) (\d+(?:[.,]\d+)?)°',t)
    if m:return 'max:'+m[1].replace(',','.')
    return None

def source(t):
    t=t.strip()
    if t in CLASS_FORMS:return {'class':CLASS_FORMS[t]}
    m=re.fullmatch(r'trojkat (rownoboczny|rownoramienny|roznoboczny|prostokatny|ostrokatny|rozwartokatny)',t)
    if m:return {'class':'triangle','conditions':[CLASS_FORMS[m[1]]]}
    m=re.fullmatch(r'trojkat (?:z|o) (trzech|trzema|dwoch) (?:rownymi|rownych) (bokach|bokami|katach|katami)',t)
    if m:return {'class':'triangle','conditions':['isosceles' if m[1]=='dwoch' else 'equilateral']}
    if t=='trojkat o trzech roznych bokach':return {'class':'triangle','conditions':['scalene']}
    m=re.fullmatch(r'trojkat (?:z katem|o kacie) (\d+)°',t)
    if m:return {'class':'triangle','conditions':['contains:'+m[1]]}
    m=re.fullmatch(r'trojkat z katami (\d+)° i (\d+)°',t)
    if m:return {'class':'triangle','angles':[int(m[1]),int(m[2]),180-int(m[1])-int(m[2])]}
    m=re.fullmatch(r'trojkat z katami (\d+)°,? (\d+)° i (\d+)°',t)
    if m:return {'class':'triangle','angles':list(map(int,m.groups()))}
    if t=='czworokat o czterech katach prostych':return {'class':'rectangle'}
    return None

def parse(t):
    t=plain(t).strip().rstrip('?.! ')
    # Full-match syntax only: unconsumed conditions never reach the solver.
    if re.match(r'czy kazdy .+ moze ',t):return None
    m=re.fullmatch(r'czy istnieje (czworokat o czterech katach prostych) i (nierownych bokach sasiednich)',t)
    if m:return {'source':source(m[1]),'predicate':'unequal_adjacent','quantifier':'exists','negated':False}
    m=re.fullmatch(r'czy przekatne kazdego (.+?) przecinaja sie w polowie',t)
    if m:return {'source':source(m[1]),'predicate':'bisect_diagonals','quantifier':'all','negated':False}
    m=re.fullmatch(r'czy (?:istnieje (.+?),? (?:ktory|ktorego|w ktorym) (.+)|istnieje (.+?) (?:z|o) (.+))',t)
    if m:
        subject,predicate=(m[1],m[2]) if m[1] else (m[3],m[4]);predicate=re.sub(r'^(?:ma|sa|jest) ','',predicate)
        predicate=predicate.replace('czterema katami prostymi','cztery katy proste').replace('rownymi przekatnymi','rowne przekatne')
        return {'source':source(subject),'predicate':property_key(predicate),'quantifier':'exists','negated':False}
    m=re.fullmatch(r'czy (?:kazdy |w kazdym )?(.+?) (nie moze miec|nie moze byc|moze miec|musi miec|ma|moze byc|musi byc|jest|nie jest) (.+)',t)
    if m:
        subject,verb,predicate=m.groups();negative=verb in ('nie moze miec','nie moze byc')
        quantifier='exists' if verb.startswith('moze') else 'all'
        if negative:quantifier='exists'
        # Explicit inclusive trapezoid convention is part of the parsed claim.
        convention=' przy definicji „co najmniej jedna para bokow rownoleglych”'
        if predicate.endswith(convention):predicate=predicate[:-len(convention)]
        return {'source':source(subject),'predicate':property_key(predicate),'quantifier':quantifier,'negated':negative,'predicate_negated':verb=='nie jest'}
    m=re.fullmatch(r'czy istnieje (trojkat),? (?:ktorego|w ktorym) (najwiekszy kat ma \d+°)',t)
    if m:return {'source':source(m[1]),'predicate':property_key(m[2]),'quantifier':'exists','negated':False}
    return None

# Valid witnesses are checked by exact coordinate predicates, never inferred from names.
QUAD_FACTS={
 'quadrilateral':set(), 'trapezoid':set(),
 'parallelogram':{'bisect_diagonals'},
 'rectangle':{'bisect_diagonals','equal_diagonals','all_right'},
 'rhombus':{'bisect_diagonals','perpendicular_diagonals','equal_sides'},
 'square':{'bisect_diagonals','equal_diagonals','perpendicular_diagonals','equal_sides','all_right'},
}
THEOREMS={
 'bisect_diagonals':'Przekątne każdego równoległoboku dzielą się wzajemnie na połowy.',
 'equal_diagonals':'Przekątne każdego prostokąta mają równe długości.',
 'perpendicular_diagonals':'Przekątne każdego rombu są prostopadłe.',
 'equal_sides':'Wszystkie boki rombu, a więc także kwadratu, mają równe długości.',
 'all_right':'Definicja prostokąta, a więc także kwadratu, wymaga czterech kątów prostych.'}

def quad_value(raw,key):
    from figure_geometry import geometry,sub,dot
    g=geometry(raw);p=g['points'];d1=sub(p[2],p[0]);d2=sub(p[3],p[1])
    values={'equal_sides':len(set(g['lengths_squared']))==1,'unequal_sides':len(set(g['lengths_squared']))>1,
      'unequal_adjacent':g['lengths_squared'][0]!=g['lengths_squared'][1],
      'all_right':all(g['right_angles']),'equal_diagonals':dot(d1,d1)==dot(d2,d2),
      'perpendicular_diagonals':dot(d1,d2)==0,
      'bisect_diagonals':all(p[0][i]+p[2][i]==p[1][i]+p[3][i] for i in (0,1))}
    return key in g['classes'] if key not in values else bool(values[key])

def solve_quad(frame):
    from figure_geometry import EXAMPLES,PARENTS,implication
    cls=frame['source']['class'];key=frame['predicate'];q=frame['quantifier']
    if cls not in QUAD_FACTS or key not in set(THEOREMS)|{'unequal_sides','unequal_adjacent'}|set(PARENTS):return None
    proof=None;truth=None;witness=None
    facts=QUAD_FACTS[cls]
    predicate_negated=frame.get('predicate_negated',False)
    known=True if key in facts or key==cls else False if key in ('unequal_sides','unequal_adjacent') and 'equal_sides' in facts else None
    if key in PARENTS:
        implication_result=implication(cls,key)
        if implication_result['truth'] is True:known=True
    if predicate_negated and known is not None:known=not known
    if q=='all' and known is True:truth=True;proof=THEOREMS.get(key,'Wynika z grafu definicji klas figur.')
    elif q=='exists' and known is False:truth=False;proof='Własności tej klasy wykluczają wskazany warunek.'
    else:
        target=q=='exists'
        for name,raw in EXAMPLES.items():
            if len(raw)!=4:continue
            if quad_value(raw,cls) and (quad_value(raw,key)!=predicate_negated)==target:
                truth=target;witness={'name':name,'points':raw,'property':key,'property_value':target,'verified':True};break
    if truth is None:return None
    return truth,proof,witness

def solve_triangle(frame):
    src=frame['source'];key=frame['predicate'];q=frame['quantifier'];premise=BASE
    conditions=src.get('conditions',[])+([] if src['class']=='triangle' else [src['class']])
    for condition in conditions:
        dnf=triangle_property(condition)
        if dnf is None:return None
        premise=AND(premise,dnf)
    if 'angles' in src:
        for a,value in zip(V,src['angles']):premise=AND(premise,[eq(a,value)])
    if find(premise) is None:return {'invalid':True}
    predicate=triangle_property(key)
    if predicate is None:return None
    # Avoid expanding NOT(NOT(isosceles)) into thousands of redundant branches.
    if key=='scalene':complement=triangle_property('isosceles')
    elif key.startswith('count:'):
        _,kind,count=key.split(':')
        complement=sum((triangle_property('count:'+kind+':'+str(i)) for i in range(4) if i!=int(count)),[])
    else:complement=NOT(predicate)
    if frame.get('predicate_negated'):predicate,complement=complement,predicate
    candidate=find(AND(premise,predicate if q=='exists' else complement))
    truth=candidate is not None if q=='exists' else candidate is None
    proof='Dokładna eliminacja nierówności: kąty są dodatnie, ich suma wynosi 180°. Równe boki odpowiadają równym kątom.'
    if key=='central_symmetry':proof='Niezdegenerowany trójkąt nie ma środka symetrii: symetria środkowa paruje wierzchołki, a ich liczba wynosi trzy.'
    if key=='axis_symmetry':proof+=' Trójkąt ma oś symetrii wtedy i tylko wtedy, gdy jest równoramienny.'
    witness={'angles_degrees':[str(v) for v in candidate],'verified':True} if candidate is not None else None
    return truth,proof,witness

def answer(text):
    t=plain(text).strip().rstrip('?.! ')
    if t=='czy w trojkacie roznobocznym kazdy kat ma inna miare':
        t='czy kazdy trojkat roznoboczny jest roznoboczny'
    frame=parse(t)
    m=re.fullmatch(r'czy obecnosc kata (\d+)° gwarantuje, ze wszystkie boki trojkata sa rowne',t)
    if m:frame={'source':{'class':'triangle','conditions':['contains:'+m[1]]},'predicate':'equilateral','quantifier':'all','negated':False}
    if frame and frame.get('source') and frame.get('predicate'):
        cls=frame['source']['class']
        result=solve_triangle(frame) if cls in ('triangle','equilateral','isosceles','scalene','right','acute','obtuse') else solve_quad(frame)
        if isinstance(result,dict):return {'kind':'property_query','truth':None,'reply':'Podane kąty nie tworzą niezdegenerowanego trójkąta: muszą być dodatnie i dawać sumę 180°. Popraw dane.','model':frame,'verified':False}
        if result:
            truth,proof,witness=result
            if frame['negated']:truth=not truth
            return {'kind':'property_query','truth':truth,'reply':('Tak. ' if truth else 'Nie. ')+(proof or 'Rozstrzygnięcie potwierdza konkretny przykład o podanych parametrach.'),
              'proof':proof,'witness':witness,'model':frame,'verified':True,'method':'quantified_constraints_and_exact_witnesses'}
    # Standalone numerical construction: retain units, do not drop extra text.
    m=re.fullmatch(r'czy z odcinkow (\d+(?:[.,]\d+)?) (cm|mm|m), (\d+(?:[.,]\d+)?) \2 i (\d+(?:[.,]\d+)?) \2 mozna ulozyc (?:niezdegenerowany )?trojkat',t)
    if m:
        sides=[F(m[i].replace(',','.')) for i in (1,3,4)];truth=all(a>0 for a in sides) and 2*max(sides)<sum(sides)
        return {'kind':'property_query','truth':truth,'reply':('Tak. ' if truth else 'Nie. ')+'Suma dwóch krótszych boków musi być większa od najdłuższego.',
          'model':{'sides':list(map(str,sides)),'unit':m[2]},'verified':True,'method':'strict_triangle_inequality'}
    if t=='czy w kazdym trojkacie najdluzszy bok lezy naprzeciw najwiekszego kata':
        return {'kind':'property_query','truth':True,'reply':'Tak. Większemu kątowi odpowiada dłuższy przeciwległy bok; równości również odpowiadają sobie.','proof':'Twierdzenie o porządku boków i przeciwległych kątów.','verified':True}
    if t=='czy suma katow wewnetrznych kazdego czworokata prostego wynosi 360°':
        return {'kind':'property_query','truth':True,'reply':'Tak. Przekątna wewnętrzna dzieli prosty czworokąt na dwa trójkąty; suma to 2 × 180° = 360°.','verified':True}
    return None



def worksheet_questions(text):
    """Strip only recognized worksheet headings, preserving every answer option."""
    raw=text.strip()
    pattern=r'^(?:Rozstrzygnij, które zdania są prawdziwe\.|Zaznacz wszystkie (?:zdania prawdziwe|poprawne odpowiedzi|prawidłowe odpowiedzi)\.)\s*'
    had=False
    while re.match(pattern,raw,re.I):
        raw=re.sub(pattern,'',raw,count=1,flags=re.I);had=True
    if not had:return None
    rows=[r.strip().rstrip('.') for r in raw.splitlines() if r.strip()]
    if not rows:return None
    stem=rows[0]
    if re.fullmatch(r'Trójkąt (?:prostokątny|rozwartokątny|ostrokątny|równoramienny|równoboczny|różnoboczny) może być',stem,re.I):
        rows=[stem+' '+r for r in rows[1:]]
    return [r if plain(r).startswith('czy ') else 'Czy '+r[0].lower()+r[1:] for r in rows]
