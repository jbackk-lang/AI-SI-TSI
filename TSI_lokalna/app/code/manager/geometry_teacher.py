"""Bounded geometry lessons: exact formula solver plus shared TSI evidence check."""
from pathlib import Path
import sympy as s
from geometry_measurements import number

A,B,C,D,H,R,L=s.symbols('a b c d h r l',positive=True)
SYMS={str(v):v for v in (A,B,C,D,H,R,L)}
# goal: (expression, explanation PL, explanation EN)
SHAPES={
 'barrel':('Beczka — profil paraboliczny','Barrel — parabolic profile',3,{'volume':s.pi*H*(8*A*A+4*A*R+3*R*R)/15}),
 'space_frame':('Szkielet przestrzenny z przekątnymi','Space frame with body diagonals',3,{'length':4*(A+B+H)+4*s.sqrt(A*A+B*B+H*H),'volume':s.pi*R*R*(4*(A+B+H)+4*s.sqrt(A*A+B*B+H*H))}),
 'envelope_four':('Koperta — prostokąt i cztery trójkąty','Envelope — rectangle and four triangles',2,{'area':A*B+A*H+B*D}),
 'envelope_panels':('Koperta — dwa panele i zakładki','Envelope — two panels and tabs',2,{'area':2*A*B+A*H/2+2*B*D+A*C}),
 'square':('Kwadrat','Square',2,{'perimeter':4*A,'area':A*A,'diagonal':s.sqrt(2)*A}),
 'rectangle':('Prostokąt','Rectangle',2,{'perimeter':2*(A+B),'area':A*B,'diagonal':s.sqrt(A*A+B*B)}),
 'triangle':('Trójkąt','Triangle',2,{'perimeter':A+B+C,'area':A*H/2}),
 'right_triangle':('Trójkąt prostokątny','Right triangle',2,{'perimeter':A+B+s.sqrt(A*A+B*B),'area':A*B/2,'hypotenuse':s.sqrt(A*A+B*B)}),
 'circle':('Koło i okrąg','Disk and circle',2,{'perimeter':2*s.pi*R,'area':s.pi*R*R}),
 'parallelogram':('Równoległobok','Parallelogram',2,{'perimeter':2*(A+B),'area':A*H}),
 'rhombus':('Romb','Rhombus',2,{'perimeter':4*A,'area':A*H}),
 'trapezoid':('Trapez','Trapezoid',2,{'perimeter':A+B+C+D,'area':(A+B)*H/2}),
 'cube':('Sześcian','Cube',3,{'volume':A**3,'surface':6*A*A,'diagonal':s.sqrt(3)*A}),
 'cuboid':('Prostopadłościan','Cuboid',3,{'volume':A*B*H,'surface':2*(A*B+A*H+B*H),'diagonal':s.sqrt(A*A+B*B+H*H)}),
 'cylinder':('Walec','Cylinder',3,{'volume':s.pi*R*R*H,'surface':2*s.pi*R*(R+H),'lateral':2*s.pi*R*H}),
 'cone':('Stożek prosty','Right cone',3,{'volume':s.pi*R*R*H/3,'surface':s.pi*R*(R+s.sqrt(R*R+H*H)),'lateral':s.pi*R*s.sqrt(R*R+H*H)}),
 'sphere':('Kula','Sphere',3,{'volume':4*s.pi*R**3/3,'surface':4*s.pi*R*R}),
 'square_pyramid':('Ostrosłup prawidłowy czworokątny','Regular square pyramid',3,{'volume':A*A*H/3,'surface':A*A+2*A*s.sqrt(H*H+A*A/4),'lateral':2*A*s.sqrt(H*H+A*A/4)}),
 'right_triangular_prism':('Graniastosłup prosty o podstawie trójkąta prostokątnego','Right prism with a right triangular base',3,{'volume':A*B*H/2,'surface':A*B+H*(A+B+s.sqrt(A*A+B*B)),'lateral':H*(A+B+s.sqrt(A*A+B*B))}),
}
GOALS={'length':('Łączna długość prętów','Total member length',1),'perimeter':('Obwód / długość okręgu','Perimeter / circumference',1),'area':('Pole','Area',2),'diagonal':('Przekątna','Diagonal',1),'hypotenuse':('Przeciwprostokątna','Hypotenuse',1),'volume':('Objętość','Volume',3),'surface':('Pole całkowite','Total surface area',2),'lateral':('Pole boczne','Lateral surface area',2)}
UNITS={'mm':s.Rational(1,1000),'cm':s.Rational(1,100),'dm':s.Rational(1,10),'m':s.Integer(1),'km':s.Integer(1000)}
SERVICE=None

def model_roles(shape,en=False):
 if shape=='barrel':return {'a':('Promień w połowie wysokości a','Mid-height radius a')[en],'r':('Promień obu den r','Both end radii r')[en],'h':('Wysokość h','Height h')[en]}
 if shape=='space_frame':return {'a':('Długość szkieletu a','Frame length a')[en],'b':('Szerokość szkieletu b','Frame width b')[en],'h':('Wysokość szkieletu h','Frame height h')[en],'r':('Promień okrągłego pręta r','Circular member radius r')[en]}
 if shape not in ('envelope_four','envelope_panels'):return {}
 return {'a':('Szerokość prostokąta a','Rectangle width a')[en],'b':('Wysokość prostokąta b','Rectangle height b')[en],'h':(('Wysokość trójkątów górnego i dolnego h₁','Top and bottom triangle height h₁') if shape=='envelope_four' else ('Wysokość zamknięcia h','Closing flap height h'))[en],'d':(('Wysokość trójkątów bocznych h₂','Side triangle height h₂') if shape=='envelope_four' else ('Szerokość bocznych pasków klejowych d','Side glue strip width d'))[en],'c':('Szerokość dolnego paska klejowego c','Bottom glue strip width c')[en]}

def model_dimensions_valid(shape,values):
 if shape=='barrel':return values[A]>=values[R]
 if shape=='space_frame' and R in values:return values[R]<=min(values[A],values[B],values[H])/10
 if shape=='envelope_four':return values[H]<=values[B] and values[D]<=values[A]
 if shape=='envelope_panels':return values[H]<=values[B] and values[C]<=values[B] and 2*values[D]<=values[A]
 return True

def schema(language='pl'):
 en=language=='en'
 return {'shapes':[{'id':key,'name':row[int(en)],'dimension':row[2],'roles':model_roles(key,en),'goals':[{'id':g,'name':GOALS[g][int(en)],'fields':sorted(str(v) for v in expr.free_symbols),'formula':str(expr),'formula_mathml':s.printing.mathml(expr,printer='presentation')} for g,expr in row[3].items()]} for key,row in SHAPES.items()], 'units':list(UNITS),'roles':{'a':('Bok a / pierwsza przyprostokątna','Side a / first leg')[en],'b':('Bok b / druga przyprostokątna','Side b / second leg')[en],'c':('Bok c','Side c')[en],'d':('Bok d','Side d')[en],'h':('Wysokość h','Height h')[en],'r':('Promień r','Radius r')[en]}}

def pyramid_comparison(volume,unit,en=False):
 reference=s.Rational(230)**2*s.Rational('146.5')/3
 physical_volume=volume*UNITS[unit]**3
 return {'label':('Wielka Piramida w Gizie — przybliżony model pierwotny','Great Pyramid of Giza — approximate original model')[en],'base_m':'230','height_m':'146.5','volume_m3':str(reference),'ratio':str(s.simplify(physical_volume/reference)),'ratio_approx':str(s.N(physical_volume/reference,8)),'sources':['https://egymonuments.gov.eg/monuments/the-great-pyramid/','https://sis.gov.eg/en/egypt/tourism/famous-cities/giza/']}

def solve(request):
 if request.get('extension'):
  from geometry_extensions import solve as extension_solve
  return extension_solve(request)
 if request.get('unknown'):
  from geometry_inverse import inverse
  return inverse(request)
 en=request.get('language')=='en'
 def t(pl,eng):return eng if en else pl
 shape=request.get('shape');goal=request.get('goal');unit=request.get('unit','cm')
 if shape not in SHAPES or goal not in SHAPES[shape][3]:raise ValueError(t('Wybierz figurę i dostępny cel.','Select a shape and an available goal.'))
 if unit not in UNITS:raise ValueError(t('Wybierz jednostkę długości.','Select a length unit.'))
 data=request.get('data',{})
 if not isinstance(data,dict) or len(data)>8:raise ValueError(t('Niepoprawna tabela danych.','Invalid data table.'))
 expr=SHAPES[shape][3][goal];required=sorted(str(v) for v in expr.free_symbols)
 missing=[key for key in required if key not in data or data[key] in ('',None)]
 if missing:return {'status':'needs_data','missing':missing,'message':t('Uzupełnij nieznane wartości: ','Supply the missing values: ')+', '.join(missing)}
 unknown=set(data)-set(required)
 if unknown:raise ValueError(t('Dodatkowe dane nie zostały uwzględnione: ','Additional data are not supported for this calculation: ')+', '.join(sorted(unknown)))
 values={};given=[]
 for key in required:
  row=data[key];input_unit=row.get('unit',unit) if isinstance(row,dict) else unit
  if input_unit not in UNITS:raise ValueError(t('Nieznana jednostka dla ','Unknown unit for ')+key)
  value=number(row.get('value','') if isinstance(row,dict) else row)
  if value.is_positive is not True or value>10**9:raise ValueError(t('Długość musi być dodatnia i nie większa niż 10⁹.','Length must be positive and at most 10⁹.'))
  values[SYMS[key]]=value*UNITS[input_unit]/UNITS[unit]
  given.append({'symbol':key,'value':str(value),'unit':input_unit,'converted':str(values[SYMS[key]])})
 if not model_dimensions_valid(shape,values):raise ValueError(t('Wymiary nie spełniają założeń wybranego modelu.','Dimensions violate the selected model assumptions.'))
 if shape=='triangle' and goal=='perimeter':
  a,b,c=(values[v] for v in (A,B,C))
  if not all(x+y>z for x,y,z in [(a,b,c),(b,c,a),(a,c,b)]):raise ValueError(t('Boki nie spełniają nierówności trójkąta.','The sides violate the triangle inequality.'))
 if shape=='rhombus' and goal=='area' and values[H]>values[A]:
  raise ValueError(t('Wysokość rombu nie może przekraczać długości boku.','A rhombus height cannot exceed its side length.'))
 if shape=='trapezoid' and goal=='perimeter':
  a,b,c,d=(values[v] for v in (A,B,C,D));delta=s.Abs(a-b)
  if (delta==0 and c!=d) or (delta!=0 and not s.Abs(c-d)<delta<c+d):
   raise ValueError(t('Podane podstawy i ramiona nie tworzą trapezu o dodatniej wysokości.','These bases and legs do not form a trapezoid with positive height.'))
 result=s.simplify(expr.subs(values));power=GOALS[goal][2];result_unit=unit+{1:'',2:'²',3:'³'}[power]
 reason=t('Obwód jest sumą długości brzegu; wynik ma jednostkę długości.','Perimeter measures the boundary; its unit is length.') if goal=='perimeter' else t('Pole mierzymy w jednostkach kwadratowych.','Area uses square units.') if power==2 else t('Objętość mierzymy w jednostkach sześciennych.','Volume uses cubic units.') if power==3 else t('Zastosuj twierdzenie Pitagorasa do właściwego trójkąta prostokątnego.','Apply the Pythagorean theorem to the appropriate right triangle.')
 steps=[t('Ujednolić jednostki wszystkich długości do ','Convert all lengths to ')+unit+'.',t('Wybrać zależność: ','Select the relation: ')+str(expr)+'.',t('Podstawić dane: ','Substitute the data: ')+', '.join(k+'='+str(values[SYMS[k]]) for k in required)+'.',t('Obliczyć i sprawdzić jednostkę wyniku.','Calculate and check the result unit.')]
 response={'status':'solved','shape':shape,'goal':goal,'dimension':SHAPES[shape][2],'formula':str(expr),'given':given,'formula_mathml':s.printing.mathml(expr,printer='presentation'),'result_mathml':s.printing.mathml(result,printer='presentation'),'exact':str(result),'approx':str(s.N(result,10)),'unit':result_unit,'steps':steps,'hints':[reason,t('Potrzebne wielkości: ','Required quantities: ')+', '.join(required),t('Użyj wzoru: ','Use the formula: ')+str(expr)],'question':t('Dlaczego wynik ma taką jednostkę?','Why does the result have this unit?'),'drawing':{'shape':shape,'labels':{key:str(values[SYMS[key]])+' '+unit for key in required},'schematic':True},'verified':True,'verification':'symbolic_substitution_and_geometric_domain'}
 if shape=='square_pyramid' and goal=='volume':response['comparison']=pyramid_comparison(result,unit,en)
 if request.get('student_answer') not in (None,''):
  answer=number(request['student_answer']);difference=s.simplify(answer-result)
  correct=difference==0 or abs(float(difference))<=1e-6*max(1,abs(float(result)))
  response['student']={'correct':bool(correct),'feedback':t('Wynik zgodny. Sprawdź jeszcze jednostkę.','The value agrees. Check the unit too.') if correct else t('Wynik niezgodny. Sprawdź podstawienie, jednostki i kolejność działań.','The value does not agree. Check substitution, units and operation order.'),'tolerance':'relative 1e-6 for decimal answers'}
 if request.get('mode')=='advanced':
  global SERVICE
  if SERVICE is None:
   from tsi_shared.evidence import EvidenceService
   SERVICE=EvidenceService(Path(__file__).resolve().parents[2]/'tsi_shared/artifacts/shared_evidence')
  fact={'entity':shape,'relation':goal,'value':str(result),'scope':'geometry-calculation','positive':True,'source':'exact-geometric-teacher'}
  audit=SERVICE({'facts':[fact],'query':{k:fact[k] for k in ('entity','relation','value','scope')}})
  response['tsi']={'model_id':audit['model_id'],'state':audit['state'],'audit':audit['audit'],'neural_reason':audit['neural_reason'],'scope':t('TSI kontroluje jawne dane wyniku. Kroki wyprowadza nauczyciel geometryczny.','TSI checks explicit result evidence. The geometry teacher derives the steps.')}
 return response

def run(request):
 if request.get('action')=='geometry_steps':
  from geometry_inverse import audit_steps
  return audit_steps(request)
 if request.get('action')=='geometry_teacher_schema':
  from geometry_extensions import schema as extension_schema
  result=schema(request.get('language','pl'));result['extensions']=extension_schema(request.get('language')=='en');return result
 return solve(request)

def audit_result(shape,goal,value,en=False):
 global SERVICE
 if SERVICE is None:
  from tsi_shared.evidence import EvidenceService
  SERVICE=EvidenceService(Path(__file__).resolve().parents[2]/'tsi_shared/artifacts/shared_evidence')
 fact={'entity':shape,'relation':goal,'value':str(value),'scope':'geometry-calculation','positive':True,'source':'exact-geometric-teacher'}
 audit=SERVICE({'facts':[fact],'query':{key:fact[key] for key in ('entity','relation','value','scope')}})
 return {'model_id':audit['model_id'],'state':audit['state'],'audit':audit['audit'],'neural_reason':audit['neural_reason'],'scope':'Explicit result evidence; exact solver checks geometry.' if en else 'Jawne dane wyniku; solver sprawdza geometrię.'}
