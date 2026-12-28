"""Scoped artificial definitions with an entity-aware ground-truth oracle."""
import random

ANSWERS={'budowla':'Budowla.','mechanizm':'Mechanizm.'}
CLARIFY='Doprecyzuj znaczenie.'
def expected(relations,word):
 values={value for entity,value in relations if entity.casefold()==word.casefold()}
 return ANSWERS[next(iter(values))] if len(values)==1 else CLARIFY
def build(form,names,split):
 questions=['Co oznacza {w}?','Wyjaśnij słowo {w}.','Jak rozumiesz słowo {w}?','Podaj znaczenie słowa {w}.'] if split=='train' else ['Jakie znaczenie ma tutaj {w}?','Co w tym opisie oznacza {w}?','Co oznacza {w}?','Wyjaśnij słowo {w}.']
 formats=['{w} to {v}.','Opis: {w} to {v}.','W tym opisie {w} to {v}.']
 rows=[];pairs=[];unclear=[]
 for ni,word in enumerate(names):
  other=names[(ni+1)%len(names)] if len(names)>1 else 'glipobok'
  for mode in range(5):
   question=questions[(ni+mode)%len(questions)].format(w=word)
   pair=[]
   for value in ANSWERS:
    opposite='mechanizm' if value=='budowla' else 'budowla'
    relations=[(word,value)]
    if mode==1:relations.insert(0,(other,opposite))
    elif mode==2:relations.append((other,opposite))
    elif mode==3:relations.append((word,value))
    elif mode==4:relations=[(other,'budowla'),(word,value),(other,'mechanizm')]
    sources=[formats[(ni+mode+j)%len(formats)].format(w=entity.capitalize(),v=v) for j,(entity,v) in enumerate(relations)]
    row=form(sources,question,expected(relations,word));row.update(kind='selected_meaning',split=split,entity=word,relations=relations,case_type=['single','distractor_first','distractor_last','repeated_consistent','unrelated_ambiguity'][mode]);pair.append(row);rows.append(row)
   pairs.append(tuple(pair))
  conditions=[[],[(other,'budowla')],[(word,'budowla'),(word,'mechanizm')],[(word,'mechanizm'),(word,'budowla')]]
  for mode,relations in enumerate(conditions):
   question=questions[(ni+mode)%len(questions)].format(w=word)
   sources=[formats[(ni+mode+j)%len(formats)].format(w=e.capitalize(),v=v) for j,(e,v) in enumerate(relations)]
   row=form(sources,question,expected(relations,word));row.update(kind='needs_clarification',split=split,entity=word,relations=relations,case_type=['missing','unrelated_only','ambiguous_forward','ambiguous_reverse'][mode]);rows.append(row);unclear.append(row)
 assert len(rows)==14*len(names)
 assert all(r['answer']==expected(r['relations'],r['entity']) for r in rows)
 assert all(a['question']==b['question'] and a['answer']!=b['answer'] for a,b in pairs)
 return rows,pairs,unclear

def datasets(form):
 train,pairs,unclear=build(form,['zamek','glip','vopa','rund'],'train')
 dev,dev_pairs,dev_unclear=build(form,['piv'],'dev')
 held,held_pairs,held_unclear=build(form,['rovek','fim'],'held')
 keys=[{(r['prompt'],r['decoder_prompt']) for r in rows} for rows in (train,dev,held)]
 assert not (keys[0]&keys[1] or keys[0]&keys[2] or keys[1]&keys[2])
 return dict(train=train,pairs=pairs,unclear=unclear,dev=dev,dev_pairs=dev_pairs,dev_unclear=dev_unclear,held=held,held_pairs=held_pairs,held_unclear=held_unclear)
