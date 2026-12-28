from pathlib import Path
import json,random,torch
from system import TSISystem
from language import LANGUAGE_OPERATORS,encode_sentences
ROOT=Path(__file__).parent;torch.set_num_threads(1);r=random.Random(67192834)
system=TSISystem(ROOT/'artifacts/best/language_prefix_300.pt')
bodies={'READ':'wartość {a}','NOT':'negację {a}','AND':'{a} oraz {b}','OR':'{a} lub {b}','XOR':'{a} albo {b}','IMPLIES':'jeśli {a}, to {b}','EQUIV':'równoważność {a} i {b}'}
forms=['Podaj {body}.','Proszę sprawdź {body}.','Dla tych danych, podaj wynik operacji: {body}.','Na tej podstawie, proszę określ jaki wynik daje {body} teraz?','Czy możesz ustalić wynik: {body}?','Rozstrzygnij proszę: {body}.']
families={'single_letter':('E','F'),'numbered_prefix':('nazwa77','nazwa778'),'Polish_words':('źródłoA','źródłoB'),'different_length':('krótka','dłuższaNazwa')}
def ref(op,a,b):
 if op=='READ':return a
 if op=='NOT':return [1,0,2][a]
 if op=='AND':return 1 if 1 in [a,b] else 2 if 2 in [a,b] else 0
 if op=='OR':return 0 if 0 in [a,b] else 2 if 2 in [a,b] else 1
 if op=='IMPLIES':return ref('OR',ref('NOT',a,b),b)
 xor=2 if 2 in [a,b] else int(a==b)
 return xor if op=='XOR' else [1,0,2][xor]
rows=[]
for family,(a,b) in families.items():
 for op in LANGUAGE_OPERATORS:
  for x in range(3):
   for y in range(3):
    for form_index,form in enumerate(forms):
     text=form.format(body=bodies[op].format(a=a,b=b));facts=[(a,x),(b,y)]
     if (x+y+form_index)%2:facts.reverse()
     rows.append(dict(instruction=text,facts=facts,operator=op,arguments=[a,a] if op in ['READ','NOT'] else [a,b],target=ref(op,x,y),family=family,form=form_index))
(ROOT/'artifacts/language_broad_frozen.json').write_text(json.dumps(rows,ensure_ascii=False),encoding='utf-8')
groups={};errors=[];decoded=[]
with torch.inference_mode():
 for i in range(0,len(rows),64):
  batch=rows[i:i+64];op,span=system.language(encode_sentences([x['instruction'] for x in batch]));op=op.argmax(-1).tolist();span=span.argmax(-1).tolist()
  for row,o,positions in zip(batch,op,span):decoded.append((LANGUAGE_OPERATORS[o],[row['instruction'][positions[k]:positions[k+1]+1] for k in [0,2]]))
for row,(op,args) in zip(rows,decoded):
 g=groups.setdefault(row['family'],dict(n=0,operator=0,arguments=0,exact_parse=0,answer=0,errors=0));g['n']+=1;o=op==row['operator'];a=args==row['arguments'];g['operator']+=o;g['arguments']+=a;g['exact_parse']+=o and a
 try:
  if op=='READ':answer=system.reasoning.base.reply(row['facts'],args[0])['answer']
  else:answer=system.reasoning.reply(row['facts'],[op,args[0]] if op=='NOT' else [op,args[0],args[1]])['answer']
  correct=['prawda','fałsz','nieznane'].index(answer)==row['target'];g['answer']+=correct
  if not(o and a) and len(errors)<32:errors.append(dict(row=row,predicted_operator=op,predicted_arguments=args,answer=answer))
 except ValueError as e:
  g['errors']+=1
  if len(errors)<32:errors.append(dict(row=row,predicted_operator=op,predicted_arguments=args,error=str(e)))
report=dict(groups=groups,error_examples=errors,families= families,scope='Diagnostic broader vocabulary/forms; fixed diagnostic names are not claimed untouched final holdout',deployed=False)
(ROOT.parents[1]/'outputs/TSI_JEZYK_SZERSZY_TEST.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(groups),flush=True)
