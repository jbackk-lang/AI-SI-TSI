"""Grounded extraction, including same-topic distractors and no-answer pairs.

Controlled source fragments are reading exercises, not asserted world facts.
The rosół anchor uses the actually fetched page's preparation/cooking times.
"""
import random

FAMILIES=[
 ('recipe',('Gotowanie','Przygotowanie','Objętość'),('Ile trwa gotowanie','Ile trwa przygotowanie','Jaka jest objętość'),('90 min','20 min','2 l')),
 ('budget',('Czynsz','Prąd','Woda'),('Ile wynosi czynsz','Ile kosztuje prąd','Ile kosztuje woda'),('800 zł','120 zł','60 zł')),
 ('meeting',('Spotkanie','Wyjazd','Powrót'),('Kiedy jest spotkanie','Kiedy jest wyjazd','Kiedy jest powrót'),('10:30','12:15','18:00')),
 ('geometry',('Obwód','Pole','Wysokość'),('Jaki jest obwód','Jakie jest pole','Jaka jest wysokość'),('24 cm','36 cm2','4 cm')),
 ('signal',('Minimum','Maksimum','Średnia'),('Jakie jest minimum','Jakie jest maksimum','Jaka jest średnia'),('2 mV','9 mV','5 mV')),
 ('transport',('Odjazd','Przyjazd','Postój'),('Kiedy jest odjazd','Kiedy jest przyjazd','Ile trwa postój'),('08:20','09:45','5 min')),
]
REFERENCE='https://aniagotuje.pl/przepis/rosol-z-kury'
HELD_VALUES={'recipe':('75 min','15 min','3 l'),'budget':('960 zł','84 zł','72 zł'),'meeting':('11:40','14:25','19:10'),
 'geometry':('32 cm','64 cm2','6 cm'),'signal':('3 mV','12 mV','7 mV'),'transport':('07:10','08:55','8 min')}

def varied_values(rng,family):
 for _ in range(100):
  if family=='recipe':values=(f'{rng.randint(30,180)} min',f'{rng.randint(5,30)} min',f'{rng.randint(1,9)} l')
  elif family=='budget':values=(f'{rng.randrange(400,1650,50)} zł',f'{rng.randint(40,240)} zł',f'{rng.randint(20,160)} zł')
  elif family=='meeting':values=tuple(f'{rng.randint(7,20):02}:{rng.randrange(0,60,5):02}' for _ in range(3))
  elif family=='geometry':values=(f'{rng.randint(20,100)} cm',f'{rng.randint(15,200)} cm2',f'{rng.randint(2,30)} cm')
  elif family=='signal':
   low=rng.randint(1,4);high=rng.randint(10,20)
   values=(f'{low} mV',f'{high} mV',f'{rng.randint(low+1,high-1)} mV')
  else:
   hour=rng.randint(6,12)
   values=(f'{hour:02}:{rng.randrange(0,60,5):02}',f'{hour+rng.randint(1,4):02}:{rng.randrange(0,60,5):02}',f'{rng.randint(3,15)} min')
  if len(set(values))==3 and not set(values)&set(HELD_VALUES[family]):return values
 raise RuntimeError('Unable to generate independent source values')

def rows(rng,count,held=False,families=None,two_fields=False):
 result=[]
 for i in range(count):
  family,names,questions,base=rng.choice(families or FAMILIES);role=rng.randrange(3)
  # New numeric combinations are held out; the requested role remains the task.
  if held:
   values=HELD_VALUES[family]
  else:values=varied_values(rng,family)
  present=i%2==0;others=[j for j in range(3) if j!=role]
  if held:order=[role,rng.choice(others)] if present else others
  else:
   count_fields=2 if two_fields else rng.choice((1,2))
   order=[role]+rng.sample(others,count_fields-1) if present else rng.sample(others,count_fields)
  rng.shuffle(order)
  # BRAK is an explicit no-answer slot, not evidence about the world.
  text='BRAK|';starts={}
  for j in order:
   text+=names[j]+': ';starts[j]=len(text.encode())+1;text+=values[j]+'. '
  question=questions[role]
  if held:question=question.replace('Ile trwa','Podaj czas:').replace('Kiedy jest','Podaj godzinę:')
  text+='\n'+question+'?'
  answer=values[role] if present else 'BRAK';start=starts[role] if present else 1
  if len(text.encode())+2>=96:raise ValueError('Context example exceeds source budget; no truncation')
  assert text.encode()[start-1:start-1+len(answer.encode())].decode()==answer
  result.append(dict(text=text,answer=answer,start=start,requested='supported' if present else 'missing',
      answer_present=present,topic=family,question=question,source_kind='controlled_reading_exercise',
      slots={names[j]:dict(value=values[j],start=starts[j]) for j in order},
      reference=None,structure_reference=REFERENCE if family=='recipe' else None))
 return result

def assessment_cases():
 # Balanced positive/no-answer cases with independent numeric values.
 return [row for i,family in enumerate(FAMILIES) for row in rows(random.Random(11012026+i),8,True,[family])]

def paired_rows(rng,count,held=False,two_fields=False):
 if count%2:raise ValueError('An even number of paired questions is required')
 result=[]
 for _ in range(count//2):
  seed=rows(rng,2,held,two_fields=two_fields)[0];body=seed['text'].rsplit('\n',1)[0]
  _,names,questions,_=next(f for f in FAMILIES if f[0]==seed['topic'])
  positive=rng.choice([i for i,name in enumerate(names) if name in seed['slots']])
  negative=rng.choice([i for i,name in enumerate(names) if name not in seed['slots']])
  for present,index in ((True,positive),(False,negative)):
   question=questions[index];text=body+'\n'+question+'?'
   selected=seed['slots'].get(names[index],dict(value='BRAK',start=1))
   row={**seed,'text':text,'question':question,'answer':selected['value'],'start':selected['start'],
        'answer_present':present,'requested':'supported' if present else 'missing'}
   assert text.encode()[row['start']-1:row['start']-1+len(row['answer'].encode())].decode()==row['answer']
   result.append(row)
 return result
