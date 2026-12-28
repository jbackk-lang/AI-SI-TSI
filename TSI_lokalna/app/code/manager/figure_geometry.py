"""Exact figure predicates, selectable bases, and witnessed class implications."""
from collections import deque
import sympy as s
from geometry_foundations import point

NAMES={'polygon':'wielokąt','triangle':'trójkąt','quadrilateral':'czworokąt','trapezoid':'trapez','parallelogram':'równoległobok','rectangle':'prostokąt','rhombus':'romb','square':'kwadrat'}
PARENTS={'triangle':['polygon'],'quadrilateral':['polygon'],'trapezoid':['quadrilateral'],'parallelogram':['trapezoid'],'rectangle':['parallelogram'],'rhombus':['parallelogram'],'square':['rectangle','rhombus'],'polygon':[]}
EXAMPLES={'triangle':[[0,0],[4,0],[1,3]],'quadrilateral':[[0,0],[4,0],[3,2],[-1,3]],'trapezoid':[[0,0],[6,0],[4,2],[1,2]],'parallelogram':[[0,0],[4,0],[5,2],[1,2]],'rectangle':[[0,0],[3,0],[3,2],[0,2]],'rhombus':[[0,0],[5,0],[8,4],[3,4]],'square':[[0,0],[2,0],[2,2],[0,2]],'obtuse_triangle':[[0,0],[4,0],[-1,3]],'right_triangle':[[0,0],[4,0],[0,3]]}
CONVENTION='Trapez ma co najmniej jedną parę boków równoległych. Kwadrat jest także prostokątem i rombem. Badamy wypukłe trójkąty i czworokąty bez samoprzecięć.'

def dot(a,b):return a[0]*b[0]+a[1]*b[1]
def cross(a,b):return a[0]*b[1]-a[1]*b[0]
def sub(a,b):return (a[0]-b[0],a[1]-b[1])

def geometry(raw):
    if not isinstance(raw,list) or len(raw) not in (3,4):raise ValueError('Podaj po kolei 3 albo 4 wierzchołki.')
    points=[point(value) for value in raw];n=len(points)
    if len(set(points))!=n:raise ValueError('Wierzchołki muszą być różne.')
    edges=[sub(points[(i+1)%n],points[i]) for i in range(n)];turns=[cross(edges[i],edges[(i+1)%n]) for i in range(n)]
    if not (all(value>0 for value in turns) or all(value<0 for value in turns)):raise ValueError('W tym ćwiczeniu figura musi być wypukła i bez samoprzecięć; boki nie mogą się zlewać.')
    lengths=[dot(edge,edge) for edge in edges];rights=[dot(edges[i-1],edges[i])==0 for i in range(n)]
    parallel=[cross(edges[0],edges[2])==0,cross(edges[1],edges[3])==0] if n==4 else [False,False]
    features=[n/4]+[float(lengths[i]==lengths[j]) if i<n and j<n else 0. for i in range(4) for j in range(i+1,4)]+[float(rights[i]) if i<n else 0. for i in range(4)]+list(map(float,parallel))
    labels={'polygon'}
    if n==3:labels.add('triangle')
    else:
        labels.add('quadrilateral')
        if any(parallel):labels.add('trapezoid')
        if all(parallel):labels.add('parallelogram')
        if all(rights):labels.add('rectangle')
        if all(value==lengths[0] for value in lengths):labels.add('rhombus')
        if 'rectangle' in labels and 'rhombus' in labels:labels.add('square')
    return {'points':points,'edges':edges,'lengths_squared':lengths,'right_angles':rights,'parallel_opposite_pairs':parallel,'features':features,'classes':sorted(labels),'n':n}

def triangle_parts(raw,base=0):
    data=geometry(raw)
    if data['n']!=3:raise ValueError('Wysokość względem wybranej podstawy pokazujemy tutaj na trójkącie.')
    if type(base) is not int or not 0<=base<3:raise ValueError('Wybierz podstawę 0, 1 albo 2.')
    a,b,c=[data['points'][(base+i)%3] for i in range(3)];v=sub(b,a);t=dot(sub(c,a),v)/dot(v,v);foot=(s.simplify(a[0]+t*v[0]),s.simplify(a[1]+t*v[1]));height=s.simplify(s.sqrt(dot(sub(c,foot),sub(c,foot))))
    return {'vertices':[{ 'name':'ABC'[i],'x':str(p[0]),'y':str(p[1])} for i,p in enumerate(data['points'])],'sides':['AB','BC','CA'],'base':['AB','BC','CA'][base],'height_from':'ABC'[(base+2)%3],'foot':[str(v) for v in foot],'height':str(height),'foot_on_side':bool(0<=t<=1),'perpendicular_verified':dot(sub(c,foot),v)==0,'plot':{'vertices':[[float(x),float(y)] for x,y in data['points']],'foot':list(map(float,foot))},'scope':'Podstawa jest wybranym bokiem. Wysokość pada na prostą zawierającą ten bok i może leżeć poza trójkątem.'}

def implication(source,target):
    if source not in NAMES or target not in NAMES:raise ValueError('Nieznana klasa figur.')
    queue=deque([(source,[source])]);seen=set()
    while queue:
        current,path=queue.popleft()
        if current==target:return {'truth':True,'path':path,'explanation':' → '.join(NAMES[key] for key in path),'method':'explicit_definition_graph'}
        if current in seen:continue
        seen.add(current);queue.extend((parent,path+[parent]) for parent in PARENTS[current])
    for name,raw in EXAMPLES.items():
        classes=geometry(raw)['classes']
        if source in classes and target not in classes:return {'truth':False,'counterexample':{'name':name,'points':raw,'classes':classes},'explanation':'Ta figura należy do klasy „'+NAMES[source]+'”, ale nie do klasy „'+NAMES[target]+'”.','method':'exactly_verified_counterexample'}
    return {'truth':None,'explanation':'Brak dowodu i sprawdzonego kontrprzykładu.','method':'explicit_unknown'}

def schema():return {'names':NAMES,'examples':EXAMPLES,'parents':PARENTS,'convention':CONVENTION}
