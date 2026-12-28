"""Bounded angle relationships used by lessons and the conversation contract."""
from fractions import Fraction
import math,re,unicodedata

def fold(value):
 return ''.join(c for c in unicodedata.normalize('NFKD',value.lower().replace('ł','l')) if not unicodedata.combining(c))

def number(value):
 text=str(value).strip().replace(',','.').removesuffix('°').strip()
 if not re.fullmatch(r'[+-]?\d{1,8}(?:\.\d{1,8}|/\d{1,8})?',text):raise ValueError('Podaj liczbę stopni lub ułamek / Enter degrees or a fraction.')
 try:return Fraction(text)
 except ZeroDivisionError:raise ValueError('Mianownik nie może być zerem / Denominator cannot be zero.') from None

def run(request):
 en=request.get('language')=='en';t=lambda pl,english:english if en else pl
 mode=request.get('model','third');values=request.get('values',{});action=request.get('action','analyze')
 if mode not in ('third','isosceles_apex','isosceles_base','equilateral','exterior','right','sides','vectors'):raise ValueError('Nieznana zależność / Unknown relationship.')
 if action not in ('analyze','hint','check','reveal'):raise ValueError('Nieznana czynność / Unknown action.')
 required={'third':['alpha','beta'],'isosceles_apex':['alpha'],'isosceles_base':['alpha'],'equilateral':[],
 'exterior':['alpha','beta'],'right':['alpha'],'sides':['a','b','c'],'vectors':['u','v']}[mode]
 if not isinstance(values,dict) or set(values)-set(required):raise ValueError('Sprawdź role danych / Check data roles.')
 missing=[key for key in required if values.get(key) in ('',None)]
 if missing:return {'status':'needs_data','missing':missing,'answer':t('Podaj znane wielkości: ','Supply the known quantities: ')+', '.join(missing)+'.'}
 if mode=='vectors':
  def vector(v):
   if not isinstance(v,list) or len(v) not in (2,3):raise ValueError('Wektor musi mieć 2 lub 3 współrzędne / Use 2D or 3D vectors.')
   return [number(x) for x in v]
  u,v=vector(values['u']),vector(values['v'])
  if len(u)!=len(v):raise ValueError('Wektory muszą mieć ten sam wymiar / Vector dimensions must match.')
  dot=sum(a*b for a,b in zip(u,v));nu=sum(a*a for a in u);nv=sum(b*b for b in v)
  if not nu or not nv:raise ValueError('Wektor zerowy nie wyznacza kąta / The zero vector has no defined angle.')
  result=math.degrees(math.acos(max(-1,min(1,float(dot)/math.sqrt(float(nu*nv))))));angles=None
  formula='cos θ = (u · v) / (‖u‖ ‖v‖)'
 elif mode=='sides':
  a,b,c=(number(values[key]) for key in ('a','b','c'))
  if min(a,b,c)<=0 or not (a+b>c and a+c>b and b+c>a):raise ValueError('Boki nie tworzą trójkąta / These sides do not form a triangle.')
  result=math.degrees(math.acos(max(-1,min(1,float((a*a+b*b-c*c)/(2*a*b))))));angles=None
  formula='cos γ = (a² + b² − c²) / (2ab)'
 else:
  parsed={key:number(values[key]) for key in required}
  if any(not 0<x<180 for x in parsed.values()):raise ValueError('Kąt wewnętrzny musi być między 0° a 180° / Interior angles must be between 0° and 180°.')
  a=parsed.get('alpha',Fraction(60));b=parsed.get('beta',Fraction(60))
  if mode in ('third','exterior'):
   if a+b>=180:raise ValueError('Suma dwóch kątów musi być mniejsza od 180° / Two angles must sum to less than 180°.')
   angles=[a,b,180-a-b];result=180-a-b if mode=='third' else a+b
   formula='γ = 180° − α − β' if mode=='third' else 'δ = α + β'
  elif mode=='isosceles_apex':result=(180-a)/2;angles=[a,result,result];formula='β = γ = (180° − α) / 2'
  elif mode=='isosceles_base':
   if a>=90:raise ValueError('Kąt przy podstawie musi być mniejszy od 90° / A base angle must be less than 90°.')
   result=180-2*a;angles=[a,a,result];formula='γ = 180° − 2α'
  elif mode=='right':
   if a>=90:raise ValueError('Podaj kąt ostry / Supply an acute angle.')
   result=90-a;angles=[a,result,Fraction(90)];formula='β = 90° − α'
  else:result=Fraction(60);angles=[result]*3;formula='α = β = γ = 180° / 3'
 hints=[t('Zaznacz dane i szukany kąt na rysunku.','Mark the givens and the unknown on a diagram.'),
 t('Suma kątów wewnętrznych trójkąta w geometrii euklidesowej wynosi 180°.','A Euclidean triangle has an interior angle sum of 180°.')] if angles is not None else [t('Sprawdź dodatnie długości i warunki stosowania wzoru.','Check the lengths and formula assumptions.')]
 if mode=='vectors':hints=[t('Sprawdź, czy oba wektory są niezerowe i mają ten sam wymiar. Potem oblicz iloczyn skalarny.','Check that both vectors are nonzero and have the same dimension. Then compute the dot product.')]
 hints.append(formula)
 data={'status':'ready','model':mode,'formula':formula,'unit':'°','drawing_angles':None,
 'answer':t('Dane wystarczą. Spróbuj obliczyć szukany kąt; możesz odsłonić wskazówkę.','The data suffice. Try finding the angle; you can reveal a hint.'),'assessment_scope':'angle_answer'}
 if action=='hint':
  index=request.get('hint_index',0)
  if not isinstance(index,int) or isinstance(index,bool) or not 0<=index<len(hints):raise ValueError('Nieprawidłowy numer wskazówki / Invalid hint index.')
  data.update(hint=hints[index],hint_count=len(hints))
 elif action=='check':
  if request.get('student_answer') in ('',None):raise ValueError(t('Wpisz własną odpowiedź w stopniach.','Enter your answer in degrees.'))
  answer=number(request['student_answer']);correct=abs(float(answer)-float(result))<=1e-6*max(1,abs(float(result)))
  data.update(status='checked',student={'correct':correct},answer=t('Poprawnie.','Correct.') if correct else t('Wynik niezgodny. Sprawdź role kątów i wybrany wzór.','The answer does not agree. Check angle roles and the selected formula.'))
 elif action=='reveal':
  exact=str(result) if isinstance(result,Fraction) else None;approx=round(float(result),8)
  data.update(status='solved',exact=exact,approx=approx,answer=f'{exact or approx}°',drawing_angles=[float(x) for x in angles] if angles is not None else None)
 return data

def read_text(text,language='pl'):
 normalized=fold(text)
 if not ('trojkat' in normalized and re.search(r'\bkat\w*',normalized)) and not ('triangle' in normalized and 'angle' in normalized):return None
 values=re.findall(r'(?<![\w.])[+-]?[0-9]{1,5}(?:[.,][0-9]{1,6}|/[0-9]{1,5})?(?:\s*°)?',text.replace('−','-'))
 unclear={'status':'needs_clarification','answer':('Podaj dwa znane kąty (np. 40° i 60°), rodzaj trójkąta lub długości trzech boków. Który kąt chcesz obliczyć?' if language=='pl' else 'Supply two known angles (e.g. 40° and 60°), the triangle type, or three side lengths. Which angle should I find?')}
 model=None
 if 'rownobocz' in normalized or 'equilateral' in normalized:model='equilateral';values=[]
 elif 'rownoramien' in normalized or 'isosceles' in normalized:
  if len(values)!=1:return unclear
  if 'wierzch' in normalized or 'apex' in normalized:model='isosceles_apex'
  elif 'podstaw' in normalized or 'base' in normalized:model='isosceles_base'
  else:return unclear
 elif len(values)==2 and not re.search(r'\bbok|\bcm\b|\bmm\b|\bmetr',normalized):model='exterior' if 'zewnetrz' in normalized or 'exterior' in normalized else 'third'
 elif len(values)==1 and ('prostokat' in normalized or 'right' in normalized):model='right'
 elif len(values)==3 and ('bok' in normalized or 'sides' in normalized):model='sides'
 if not model:return unclear
 keys=['a','b','c'] if model=='sides' else ['alpha','beta']
 try:return run({'model':model,'values':dict(zip(keys,values)),'action':'reveal','language':language})
 except ValueError as error:return {'status':'needs_clarification','answer':str(error)}
