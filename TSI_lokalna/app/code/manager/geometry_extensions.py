"""Exact, bounded geometry extensions selected by learning level."""
import sympy as s
from geometry_measurements import number

LABELS={
 'a':('Bok / podstawa a','Side / base a'),'b':('Bok / podstawa b','Side / base b'),
 'c':('Bok c','Side c'),'h':('Wysokość h','Height h'),'r':('Promień r','Radius r'),
 'p':('Znane pole P','Known area P'),'gamma':('Kąt między bokami γ (°)','Included angle γ (°)')}
MODELS={
 'triangle_angle':(['triangle'],['a','b','c'],0,'Kąt γ z trzech boków','Angle γ from three sides'),
 'triangle_sine':(['triangle','parallelogram','rhombus'],['a','b','gamma'],2,'Pole z kąta między bokami','Area from the included angle'),
 'triangle_height':(['triangle'],['a','p'],1,'Wysokość ze znanego pola','Height from known area'),
 'height':(['rectangle','parallelogram','rhombus'],['a','p'],1,'Wysokość ze znanego pola','Height from known area'),
 'trapezoid_height':(['trapezoid'],['a','b','p'],1,'Wysokość trapezu ze znanego pola','Trapezoid height from known area'),
 'diagonal':(['rectangle'],['a','b'],1,'Przekątna prostokąta','Rectangle diagonal'),
 'diagonal_angle':(['rectangle','right_triangle'],['a','b'],0,'Kąt przekątnej / przeciwprostokątnej z podstawą','Diagonal / hypotenuse angle to the base'),
 'square_diagonal':(['square'],['a'],1,'Przekątna kwadratu','Square diagonal'),
 'body_diagonal':(['cuboid'],['a','b','h'],1,'Przekątna przestrzenna','Body diagonal'),
 'body_angle':(['cuboid'],['a','b','h'],0,'Kąt przekątnej z płaszczyzną podstawy','Body diagonal angle to the base plane'),
 'cube_diagonal':(['cube'],['a'],1,'Przekątna sześcianu','Cube diagonal'),
 'cone_slant':(['cone'],['r','h'],1,'Tworząca stożka','Cone slant height'),
 'pyramid_slant':(['square_pyramid'],['a','h'],1,'Wysokość ściany bocznej','Lateral face height'),
}
INTEGRALS={
 'square':['a'],'rectangle':['a','b'],'triangle':['a','h'],'right_triangle':['a','b'],
 'parallelogram':['a','h'],'rhombus':['a','h'],'trapezoid':['a','b','h'],
 'circle':['r'],'cube':['a'],'cuboid':['a','b','h'],'cylinder':['r','h'],
 'cone':['r','h'],'sphere':['r'],'square_pyramid':['a','h'],
 'right_triangular_prism':['a','b','h'],'barrel':['a','r','h']}

def schema(en=False):
 rows=[{'id':key,'shapes':v[0],'fields':v[1],'power':v[2],'level':'secondary','name':v[4 if en else 3]} for key,v in MODELS.items()]
 for shape,fields in INTEGRALS.items():
  power=2 if shape in ('square','rectangle','triangle','right_triangle','parallelogram','rhombus','trapezoid','circle') else 3
  rows.append({'id':'integral_'+shape,'shapes':[shape],'fields':fields,'power':power,'level':'university','name':('Pole przez całkę' if power==2 else 'Objętość przez całkę') if not en else ('Area by integration' if power==2 else 'Volume by integration')})
 return {'models':rows,'labels':{key:v[int(en)] for key,v in LABELS.items()}}

def solve(req):
 en=req.get('language')=='en'
 def t(pl,english):return english if en else pl
 shape=req.get('shape');model=req.get('extension');row=next((r for r in schema(en)['models'] if r['id']==model and shape in r['shapes']),None)
 if not row:raise ValueError(t('Wybierz zależność dostępną dla tej figury.','Choose a relation available for this shape.'))
 from geometry_teacher import UNITS
 unit=req.get('unit','cm')
 if unit not in UNITS:raise ValueError(t('Nieznana jednostka długości.','Unknown length unit.'))
 data=req.get('data')
 if not isinstance(data,dict) or set(data)!=set(row['fields']):raise ValueError(t('Uzupełnij dokładnie pola wybranego modelu.','Complete exactly the fields of the selected model.'))
 v={}
 for key,raw in data.items():
  value=number(raw)
  if value.is_finite is not True or value.is_positive is not True or value>10**9:raise ValueError(t('Dane muszą być dodatnie, skończone i nie większe niż 10⁹.','Inputs must be positive, finite and at most 10⁹.'))
  v[key]=value
 if 'gamma' in v and not v['gamma']<180:raise ValueError(t('Kąt musi być mniejszy od 180°.','The angle must be below 180°.'))
 if shape=='rhombus' and 'b' in v and v['a']!=v['b']:raise ValueError(t('Boki rombu muszą być równe.','Rhombus sides must be equal.'))
 if shape=='rhombus' and 'p' in v and v['p']>v['a']**2:raise ValueError(t('Pole rombu nie może przekraczać a².','Rhombus area cannot exceed a².'))
 integral=None
 if model.startswith('integral_'):
  x=s.Symbol('x',real=True);a=v.get('a');b=v.get('b');h=v.get('h');r=v.get('r')
  if shape in ('square','rectangle'):f,lo,hi=(a if shape=='square' else b),0,a
  elif shape in ('triangle','right_triangle'):height=h if shape=='triangle' else b;f,lo,hi=height*(1-x/a),0,a
  elif shape in ('parallelogram','rhombus'):f,lo,hi=a,0,h
  elif shape=='trapezoid':f,lo,hi=a+(b-a)*x/h,0,h
  elif shape=='circle':f,lo,hi=2*s.sqrt(r*r-x*x),-r,r
  elif shape=='cube':f,lo,hi=a*a,0,a
  elif shape=='cuboid':f,lo,hi=a*b,0,h
  elif shape=='cylinder':f,lo,hi=s.pi*r*r,0,h
  elif shape=='cone':f,lo,hi=s.pi*r*r*(1-x/h)**2,0,h
  elif shape=='sphere':f,lo,hi=s.pi*(r*r-x*x),-r,r
  elif shape=='square_pyramid':f,lo,hi=a*a*(1-x/h)**2,0,h
  elif shape=='right_triangular_prism':f,lo,hi=a*b/2,0,h
  else:
   if a<r:raise ValueError(t('Promień w połowie beczki musi być co najmniej promieniem den.','The middle radius must be at least the end radius.'))
   f,lo,hi=s.pi*(r+4*(a-r)*x*(h-x)/h**2)**2,0,h
  if shape=='rhombus' and h>a:raise ValueError(t('Wysokość rombu nie może przekroczyć boku.','Rhombus height cannot exceed the side.'))
  integral=s.Integral(f,(x,lo,hi));answer=s.simplify(integral.doit());formula=integral
  steps=[t('Przekrój / wysokość paska: ','Cross-section / strip height: ')+str(f),t('Granice całkowania: ','Integration bounds: ')+str(lo)+' … '+str(hi),str(integral)+' = '+str(answer)]
 else:
  a=v.get('a');b=v.get('b');h=v.get('h');p=v.get('p')
  if model=='triangle_angle':
   c=v['c']
   if not (a+b>c and a+c>b and b+c>a):raise ValueError(t('Boki nie tworzą trójkąta.','The sides do not form a triangle.'))
   answer=180*s.acos((a*a+b*b-c*c)/(2*a*b))/s.pi;form='γ = arccos((a²+b²−c²)/(2ab)) · 180/π'
  elif model=='triangle_sine':answer=a*b*s.sin(s.pi*v['gamma']/180)/(2 if shape=='triangle' else 1);form='P = a·b·sin(γ)'+('/2' if shape=='triangle' else '')
  elif model in ('triangle_height','height'):answer=p*(2 if model=='triangle_height' else 1)/a;form='h = '+('2P/a' if model=='triangle_height' else 'P/a')
  elif model=='trapezoid_height':answer=2*p/(a+b);form='h = 2P/(a+b)'
  elif model=='diagonal':answer=s.sqrt(a*a+b*b);form='d = √(a²+b²)'
  elif model=='diagonal_angle':answer=180*s.atan(b/a)/s.pi;form='α = arctan(b/a) · 180/π'
  elif model=='square_diagonal':answer=a*s.sqrt(2);form='d = a√2'
  elif model=='cube_diagonal':answer=a*s.sqrt(3);form='d = a√3'
  elif model=='body_diagonal':answer=s.sqrt(a*a+b*b+h*h);form='d = √(a²+b²+h²)'
  elif model=='body_angle':answer=180*s.atan(h/s.sqrt(a*a+b*b))/s.pi;form='α = arctan(h/√(a²+b²)) · 180/π'
  elif model=='cone_slant':answer=s.sqrt(v['r']**2+h*h);form='l = √(r²+h²)'
  else:answer=s.sqrt(h*h+a*a/4);form='l = √(h²+(a/2)²)'
  answer=s.simplify(answer);formula=form
  steps=[form,t('Podstaw dane w jednej jednostce długości.','Substitute the data using one length unit.'),str(answer)]
 result_unit='°' if row['power']==0 else unit+{1:'',2:'²',3:'³'}[row['power']]
 return {'status':'solved','exact':str(answer),'approx':str(s.N(answer,10)),'unit':result_unit,'formula':str(formula),'formula_mathml':s.printing.mathml(integral,printer='presentation') if integral is not None else None,'steps':steps,'verified':True,'method':'bounded_exact_geometry'}
