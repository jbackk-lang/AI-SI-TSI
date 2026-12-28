"""Exact educational axial mechanics; explicit material and boundary data."""
import sympy as s
from geometry_inverse import expression
UNITS={'N':('force',s.Integer(1)),'kN':('force',s.Integer(1000)),'Pa':('stress',s.Integer(1)),'MPa':('stress',s.Integer(10)**6),'GPa':('stress',s.Integer(10)**9),'m':('length',s.Integer(1)),'cm':('length',s.Rational(1,100)),'mm':('length',s.Rational(1,1000)),'m²':('area',s.Integer(1)),'cm²':('area',s.Rational(1,10000)),'mm²':('area',s.Rational(1,10**6)),'m⁴':('inertia',s.Integer(1)),'cm⁴':('inertia',s.Rational(1,10**8)),'mm⁴':('inertia',s.Rational(1,10**12)),'1':('scalar',s.Integer(1))}
F,L,E,A,I,K,SY,G=s.symbols('F L E A I K sigma_limit gamma',positive=True)
FIELDS={'F':('force',F),'L':('length',L),'E':('stress',E),'A':('area',A),'I':('inertia',I),'K':('scalar',K),'limit':('stress',SY),'gamma':('scalar',G)}
MODELS={'stress':(F/A,['F','A'],'MPa',s.Integer(10)**6),'elongation':(F*L/(E*A),['F','L','E','A'],'mm',s.Rational(1,1000)),'axial_limit':(SY*A/G,['limit','A','gamma'],'kN',s.Integer(1000)),'buckling':(s.pi**2*E*I/(K*L)**2,['E','I','K','L','A','limit'],'kN',s.Integer(1000))}
def run(request):
 en=request.get('language')=='en';t=lambda p,e:e if en else p
 name=request.get('model');data=request.get('data',{})
 if name not in MODELS or not isinstance(data,dict):raise ValueError(t('Wybierz model i podaj dane.','Select a model and supply data.'))
 formula,required,unit,scale=MODELS[name]
 if set(data)-set(required):raise ValueError(t('Dodatkowe dane nie należą do tego modelu.','Additional data do not belong to this model.'))
 if any(not isinstance(v,dict) for v in data.values()):raise ValueError('Invalid field data')
 missing=[k for k in required if k not in data or data[k].get('value') in ('',None)]
 if missing:return {'status':'needs_data','missing':missing,'message':t('Uzupełnij: ','Supply: ')+', '.join(missing)}
 values={};given=[]
 for key in required:
  row=data[key]
  if not isinstance(row,dict):raise ValueError('Invalid field')
  u=row.get('unit');dimension,symbol=FIELDS[key]
  if u not in UNITS or UNITS[u][0]!=dimension:raise ValueError(t('Niezgodna jednostka: ','Incompatible unit: ')+key)
  value,_=expression(row['value'])
  if value.free_symbols or value.is_positive is not True or value>10**15:raise ValueError(t('Wartości muszą być dodatnie i w zakresie do 10¹⁵.','Values must be positive and at most 10¹⁵.'))
  if key=='gamma' and value<1:raise ValueError(t('Współczynnik γ musi wynosić co najmniej 1.','Factor γ must be at least 1.'))
  values[symbol]=value*UNITS[u][1];given.append({'field':key,'value':str(value),'unit':u,'si':str(values[symbol])})
 result=s.simplify(formula.subs(values)/scale)
 assumptions={'stress':t('Jednoosiowa siła osiowa i równomierne naprężenie na przekroju.','Axial uniaxial force with uniform section stress.'),'elongation':t('Pręt pryzmatyczny, stałe E i A, liniowa sprężystość i małe odkształcenia. Wynik jest wartością bezwzględną zmiany długości.','Prismatic member, constant E and A, linear elasticity and small strains. The result is the magnitude of the length change.'),'axial_limit':t('Uproszczona granica siły z podanego naprężenia granicznego i współczynnika γ. Nie obejmuje wyboczenia, zginania, połączeń ani nośności całej kratownicy.','Simplified force limit from the supplied limiting stress and factor γ. Excludes buckling, bending, joints and whole-frame capacity.'),'buckling':t('Idealny prosty, smukły pręt, osiowe ściskanie, liniowa sprężystość. I dotyczy najsłabszej osi; K określa długość efektywną. To obciążenie krytyczne Eulera, nie dopuszczalne obciążenie konstrukcji.','Ideal straight slender member, axial compression and linear elasticity. I is for the weakest axis; K defines effective length. This is the Euler critical load, not a permissible structural load.')}[name]
 response={'status':'solved','model':name,'exact':str(result),'approx':str(s.N(result,12)),'unit':unit,'formula':str(formula),'formula_mathml':s.printing.mathml(formula,printer='presentation'),'given':given,'assumptions':assumptions,'steps':[t('Przelicz wszystkie dane na zgodne jednostki SI.','Convert all inputs to consistent SI units.'),t('Podstaw do wzoru: ','Substitute into: ')+str(formula),t('Sprawdź jednostkę i zakres założeń modelu.','Check the unit and model assumptions.')],'sources':['https://ocw.mit.edu/courses/1-050-engineering-mechanics-i-fall-2007/pages/lecture-notes/']}
 if name=='buckling':
  stress=s.simplify((result*scale)/values[A]);response.update(slenderness=str(s.N(values[K]*values[L]/s.sqrt(values[I]/values[A]),8)),euler_stress_mpa=str(s.N(stress/10**6,10)),elastic_check=bool(stress<=values[SY]))
  response['message']=t('Naprężenie krytyczne przekracza podaną granicę sprężystości — model Eulera nie wyznacza tutaj nośności.','Critical stress exceeds the supplied elastic limit — Euler does not determine capacity here.') if stress>values[SY] else t('Naprężenie krytyczne mieści się w podanym zakresie sprężystym; pozostałe założenia Eulera nadal wymagają spełnienia.','Critical stress is within the supplied elastic range; the other Euler assumptions must still hold.')
 if request.get('student_answer') not in ('',None):
  answer,_=expression(request['student_answer']);correct=not answer.free_symbols and abs(float(answer-result))<=1e-6*max(1,abs(float(result)));response['student']={'correct':bool(correct),'message':t('Wynik zgodny.','The result agrees.') if correct else t('Sprawdź jednostki, potęgi i podstawienie.','Check units, powers and substitution.')}
 return response
