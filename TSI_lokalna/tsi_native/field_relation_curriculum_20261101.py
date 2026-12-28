"""Variable-length values and label prefixes; no held-out answers in lessons."""
from source_context_curriculum_20261101 import paired_rows

def relation_pairs(rng,count):
 result=[]
 while len(result)<count:
  pair=paired_rows(rng,2)
  if rng.random()<.65:
   slots=pair[0]['slots'];changes={}
   for name,slot in slots.items():
    old=slot['value'];new=old
    if old.endswith(' min'):
     n=int(old.split()[0]);new=f'{n} minut' if rng.random()<.5 else f'{n//60} godz. {n%60} minut'
    elif old.endswith(' zł') and rng.random()<.5:new=old.replace(' zł',' złotych')
    changes[name]=(old,new)
   for row in pair:
    body=row['text'].rsplit('\n',1)[0]
    for name,(old,new) in changes.items():
     # Use the same label form for both questions to the same source.
     label=('Czas '+name.lower()) if name in ('Gotowanie','Przygotowanie') else name
     body=body.replace(name+': '+old,label+': '+new)
     if row['answer_present'] and row['answer']==old:row['answer']=new
    row['text']=body+'\n'+row['question']+'?'
    row['start']=len(body[:body.index(row['answer'])].encode())+1 if row['answer_present'] else 1
   if any(len(r['text'].encode())+3>96 for r in pair):continue
  result.extend(pair)
 return result
