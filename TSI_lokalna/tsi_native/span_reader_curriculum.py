"""Counterfactual supervision; runtime contains none of these data builders."""
import random

NAMES={
 'train':[('Ola','Oli'),('Jan','Jana'),('Ania','Ani'),('Igor','Igora'),('Tomek','Tomka'),('Sara','Sary'),('Leon','Leona'),('Maja','Mai'),('Kamil','Kamila'),('Nina','Niny'),('Paweł','Pawła'),('Basia','Basi')],
 'dev':[('Dorota','Doroty'),('Wiktor','Wiktora'),('Iga','Igi'),('Robert','Roberta')],
 'held':[('Ewa','Ewy'),('Adam','Adama'),('Zosia','Zosi'),('Piotr','Piotra')],
}
COLOURS=['czerwony','niebieski','zielony','żółty','czarny','biały']
ITEMS=['plecak','parasol','rower']
def build():
 out={}
 for split,count,seed in [('train',1600,261028),('dev',160,261029),('held',240,261030)]:
  rng=random.Random(seed);rows=[];seen=set()
  while len(rows)<count:
   first,second=rng.sample(NAMES[split],2);c1,c2=rng.sample(COLOURS,2);item=rng.choice(ITEMS);target=rng.randrange(2);missing=rng.random()<0.22;order=rng.randrange(2)
   people=[first,second];values=[c1,c2];statements=[]
   for i,(name,gen) in enumerate(people):
    colour=values[i]
    if missing and i==target:statements.append(f'{name} ma {item}.')
    else:
     t=rng.randrange(3)
     statements.append([f'{name} ma {colour} {item}.',f'{colour.capitalize()} {item} ma {name}.',f'{name}: {item} jest {colour}.'][t])
   if order:statements.reverse()
   context=' '.join(statements);name,gen=people[target]
   question=rng.choice([f'Jakiego koloru jest {item} {gen}?',f'Podaj kolor przedmiotu, który ma {name}.',f'Jaki kolor ma {item}, który posiada {name}?'])
   key=(context,question)
   if key in seen:continue
   seen.add(key);span=None;answer=None
   if not missing:
    # Unique distinct values identify gold offsets only in data preparation.
    answer=values[target];a=context.casefold().index(answer);span=[a,a+len(answer)]
    answer=context[span[0]:span[1]]
   rows.append(dict(id=f'{split}-{len(rows)}',context=context,question=question,answer=answer,answer_span=span,missing=missing))
  out[split]=rows
 # Entity partitions are disjoint, not merely different number combinations.
 assert not (set(NAMES['train'])&set(NAMES['held']))
 return out
