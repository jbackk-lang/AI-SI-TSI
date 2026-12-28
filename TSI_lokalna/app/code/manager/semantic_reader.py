"""Compose source clauses into a shared mathematical relation graph.

Bounded mathematical vocabulary; no claim of general natural language.
"""
import re
import sympy as s
from semantic_graph import Graph
from semantic_source import Source,expression,terms

NUM=r'\d{1,9}(?:[.,]\d{1,6})?'
FRACTION=rf'{NUM}(?:\s*/\s*{NUM})?'
def number(value):return s.Rational(value.replace(' ','').replace(',','.'))

def sequence(src):
    if 'ciag' not in src.text or 'trzywyrazowy' not in src.text:return None
    g=Graph(src.original,'arithmetic_sequence')
    intent=src.take(r'\bwyznacz wartosc (?P<variable>[a-z]),? dla ktorej\b','Niewiadoma i cel')
    data=src.take(r'\btrzywyrazowy ciag\s*\((?P<terms>.+)\)\s+jest arytmetyczny\b','Trzy wyrazy i definicja ciągu arytmetycznego')
    if not intent or not data:return src.finish(g)
    name=intent['variable'];x=g.quantity(name,'parametr '+name);g.targets=[name]
    try:values=[expression(value,{name:x}) for value in terms(data['terms'])]
    except (ValueError,SyntaxError) as error:
        g.issues=[src.issue(data,str(error),'expression','terms')];g.evidence=src.evidence;return g
    if len(values)!=3:
        g.issues=[src.issue(data,'Podaj dokładnie trzy wyrazy ciągu.','terms','terms')];g.evidence=src.evidence;return g
    g.equation('Równość kolejnych różnic',values[1]-values[0]-(values[2]-values[1]))
    order=src.take(r'\bi (?P<order>nierosnacy|niemalejacy|malejacy|rosnacy|staly)\b','Warunek uporządkowania ciągu')
    if order:
        for a,b in zip(values,values[1:]):
            predicate={'malejacy':a>b,'rosnacy':a<b,'nierosnacy':a>=b,'niemalejacy':a<=b,'staly':s.Eq(a,b)}[order['order']]
            g.condition('Porządek kolejnych wyrazów: '+order['order'],predicate)
    return src.finish(g)

def class_balance(src):
    if 'uczniow klasy' not in src.text or 'miejsca' not in src.text:return None
    g=Graph(src.original,'count_balance','uczniowie')
    capacity=src.take(rf'\bna (?P<vehicle>statku wycieczkowym|statku|autokarze) (?:sa|jest) (?P<n>{NUM}) miejsc(?:a)?(?: dla pasazerow)?\b','Łączna liczba miejsc')
    actors=src.take(r'\buczniowie klas (?P<a>[a-z0-9]+) i (?P<b>[a-z0-9]+) planuja wycieczke tym (?:statkiem|autokarem)\b','Nazwy dwóch grup')
    if not capacity or not actors:return src.finish(g)
    names=[actors['a'],actors['b']]
    if names[0]==names[1]:
        g.issues=[src.issue(actors,'Wskaż dwie różne grupy.','groups')];return g
    symbols={name:g.quantity(name,'liczba uczniów klasy '+name.upper(),'positive_integer') for name in names}
    limit=number(capacity['n']);g.targets=names
    bound=src.take(rf'\bw kazdej z tych klas jest mniej niz (?P<n>{NUM}) uczniow\b','Górne ograniczenie liczebności klas')
    if bound:
        for x in symbols.values():g.condition('Liczebność klasy jest mniejsza niż '+bound['n'],x<number(bound['n']))
    purpose=src.take(r'\baby wszystkie miejsca dla pasazerow byly na (?:statku|autokarze) zajete,? nalezy\b','Każdy z podanych wariantów zapełnia pojazd')
    if purpose:
        for i in range(2):
            clause=src.take(rf'\bdo wszystkich uczniow klasy (?P<whole>[a-z0-9]+) dolaczyc (?P<fraction>{FRACTION}) uczniow klasy (?P<part>[a-z0-9]+)\b','Wariant zapełnienia '+str(i+1))
            if not clause:break
            if clause['whole'] not in symbols or clause['part'] not in symbols or clause['whole']==clause['part']:
                g.issues=[src.issue(clause,'Wariant musi odnosić się do dwóch zadeklarowanych grup.','groups')];return g
            try:fraction=number(clause['fraction'])
            except (ValueError,ZeroDivisionError):
                g.issues=[src.issue(clause,'Podaj poprawny ułamek liczebności.','fraction','fraction')];return g
            if not 0<fraction<=1:
                g.issues=[src.issue(clause,'Udział grupy musi być większy od zera i nie większy niż całość.','fraction','fraction')];return g
            g.equation('Cała grupa '+clause['whole'].upper()+' i część grupy '+clause['part'].upper(),symbols[clause['whole']]+fraction*symbols[clause['part']]-limit)
        if len(g.relations)==2:src.take(r'\balbo\b','Dwa opisane warianty zajęcia wszystkich miejsc')
    goal=src.take(r'\bilu uczniow jest w kazdej z tych klas\b','Szukane liczebności obu klas')
    if not goal:g.targets=[]
    return src.finish(g)

def trapezoid_angles(src):
    if 'trapezie prostokatnym' not in src.text or 'miar' not in src.text:return None
    g=Graph(src.original,'right_trapezoid_angles','°')
    shape=src.take(r'\bw trapezie prostokatnym\b','Trapez prostokątny: dwa kąty proste')
    if not shape:return None
    a=g.quantity('alpha','kąt ostry','positive');b=g.quantity('beta','kąt rozwarty','positive')
    r1=g.quantity('gamma','pierwszy kąt prosty',value=s.Integer(90));r2=g.quantity('delta','drugi kąt prosty',value=s.Integer(90))
    g.equation('Suma kątów czworokąta',a+b+r1+r2-360)
    g.condition('Kąt ostry ma mniej niż 90°',a<90);g.condition('Kąt rozwarty ma więcej niż 90°',b>90);g.condition('Kąt rozwarty ma mniej niż 180°',b<180)
    comparison=src.take(rf'\bmiara kata (?P<which>rozwartego|ostrego) jest o (?P<difference>{NUM})\s*(?:°|stopni) (?P<direction>mniejsza|wieksza) od sumy miar pozostalych katow\b','Porównanie kąta z sumą pozostałych')
    if comparison:
        subject=b if comparison['which']=='rozwartego' else a
        other=a if comparison['which']=='rozwartego' else b
        signed=number(comparison['difference'])*(-1 if comparison['direction']=='mniejsza' else 1)
        g.equation('Podane porównanie miar kątów',subject-(other+r1+r2)-signed)
    goal=src.take(r'\b(?:wyznacz|oblicz) miary katow tego trapezu\b','Szukane cztery kąty')
    if goal:g.targets=['alpha','beta','gamma','delta']
    return src.finish(g)

def cone(src):
    if 'stozka' not in src.text or 'tworzaca' not in src.text:return None
    g=Graph(src.original,'cone_quantities')
    slant=src.take(rf'\btworzaca stozka ma dlugosc (?P<value>{NUM})(?: (?P<unit>mm|cm|dm|m))?\b','Długość tworzącej stożka')
    angle=src.take(rf'\bkat rozwarcia (?:tego )?stozka ma miare (?P<value>{NUM})\s*(?:°|stopni)','Pełny kąt rozwarcia stożka')
    goal=src.take(r'\b(?:oblicz|wyznacz) (?P<goal>objetosc|wysokosc|promien podstawy|pole powierzchni calkowitej) (?:tego )?stozka\b','Szukana wielkość stożka')
    if not slant or not angle or not goal:return src.finish(g)
    unit=slant['unit'] or 'jednostka';opening=number(angle['value']);length=number(slant['value'])
    l=g.quantity('l','tworząca','positive',unit,length);theta=g.quantity('theta','kąt rozwarcia','positive','°',opening)
    r=g.quantity('r','promień podstawy','positive',unit);h=g.quantity('h','wysokość','positive',unit)
    v=g.quantity('V','objętość','positive',unit+'³');area=g.quantity('S','pole powierzchni całkowitej','positive',unit+'²')
    g.condition('Kąt rozwarcia jest mniejszy niż 180°',theta<180)
    g.equation('Promień w połowie przekroju osiowego',r-l*s.sin(theta*s.pi/360))
    g.equation('Wysokość w połowie przekroju osiowego',h-l*s.cos(theta*s.pi/360))
    g.equation('Objętość stożka',v-s.pi*r*r*h/3)
    g.equation('Pole powierzchni stożka',area-s.pi*r*(r+l))
    target={'objetosc':'V','wysokosc':'h','promien podstawy':'r','pole powierzchni calkowitej':'S'}[goal['goal']]
    g.targets=[target];g.unit=g.quantities[target]['unit']
    return src.finish(g)

def cuboid(src):
    if 'prostopadlosciany' not in src.text or 'dziedzine funkcji' not in src.text:return None
    g=Graph(src.original,'cuboid_function_and_extremum','jednostka')
    shape=src.take(r'\brozwazamy wszystkie prostopadlosciany (?P<vertices>[a-z]{8}),? w ktorych\b','Prostopadłościan i nazwy wierzchołków')
    edge=src.take(rf'\bkrawedz (?P<edge>[a-z]{{2}}) ma dlugosc (?P<n>{NUM})\b','Podana krawędź')
    total=src.take(rf'\bsuma dlugosci wszystkich krawedzi wychodzacych z wierzcholka (?P<vertex>[a-z]) jest rowna (?P<n>{NUM})\b','Suma trzech krawędzi przy wierzchołku')
    function=src.take(r'\bniech (?P<name>[a-z])\((?P<var>[a-z])\) oznacza funkcje (?P<measure>pola powierzchni calkowitej|objetosci) takiego prostopadloscianu w zaleznosci od dlugosci (?P=var) krawedzi (?P<edge>[a-z]{2})\b','Definicja funkcji i jej argumentu')
    if not all((shape,edge,total,function)):return src.finish(g)
    vertices=shape['vertices'];vertex=total['vertex'];fixed=edge['edge'];variable_edge=function['edge']
    valid=len(set(vertices))==8 and vertex in vertices
    if valid:
        i=vertices.index(vertex);level=i//4;local=i%4
        adjacent={vertices[level*4+(local+1)%4],vertices[level*4+(local-1)%4],vertices[(i+4)%8]}
        def incident(pair):return len(set(pair))==2 and vertex in pair and next(c for c in pair if c!=vertex) in adjacent
        valid=incident(fixed) and incident(variable_edge) and set(fixed)!=set(variable_edge)
    if not valid:
        g.issues=[src.issue(match,'Podana i zmienna krawędź muszą być różnymi krawędziami wychodzącymi ze wskazanego wierzchołka. Przekątna nie jest krawędzią.','edges') for match in (edge,function)];g.evidence=src.evidence;return g
    src.take(r'\boraz\b','Oba podane warunki obowiązują równocześnie')
    src.take(r'\(zobacz rysunek\)','Odwołanie do rysunku; wszystkie potrzebne długości i zależności podano w tekście')
    fname=function['name'];varname=function['var'];x=g.quantity(varname,'długość krawędzi '+variable_edge.upper(),'positive')
    y=g.quantity('other','długość trzeciej krawędzi przy wierzchołku '+vertex.upper(),'positive')
    a=g.quantity('fixed','długość krawędzi '+fixed.upper(),'positive',value=number(edge['n']))
    budget=g.quantity('edge_sum','suma długości trzech krawędzi','positive',value=number(total['n']))
    g.equation('Suma trzech krawędzi przy wierzchołku',x+y+a-budget)
    function_goal=src.take(r'\bwyznacz wzor i dziedzine funkcji '+re.escape(fname)+r'\b','Szukany wzór i dziedzina funkcji')
    optimum=src.take(r'\boblicz dlugosc '+re.escape(varname)+r' krawedzi '+re.escape(variable_edge)+r' tego z rozwazanych prostopadloscianow,? ktorego (?P<measure>pole powierzchni calkowitej|objetosc) jest (?P<direction>najwieksze|najmniejsze|najwieksza|najmniejsza)\b','Szukane ekstremum funkcji')
    if function_goal and optimum:
        area=function['measure']=='pola powierzchni calkowitej'
        if area!=(optimum['measure']=='pole powierzchni calkowitej'):
            g.issues=[src.issue(optimum,'Definicja funkcji i cel optymalizacji wskazują różne wielkości.','objective')];g.evidence=src.evidence;return g
        objective=2*(x*y+a*x+a*y) if area else a*x*y
        g.targets=[varname,'other'];g.objective={'variable':x,'expression':objective,'direction':'max' if optimum['direction'].startswith('najwiek') else 'min','name':fname.upper(),'unit':g.unit+('²' if area else '³')}
    return src.finish(g)

READERS=(sequence,class_balance,trapezoid_angles,cone,cuboid)
def compile_graph(text):
    if not isinstance(text,str) or not 1<=len(text.strip())<=1000:return None
    for reader in READERS:
        graph=reader(Source(text))
        if graph is not None:return graph
    return None

def run(text):
    graph=compile_graph(text)
    return graph.solve() if graph is not None else None
