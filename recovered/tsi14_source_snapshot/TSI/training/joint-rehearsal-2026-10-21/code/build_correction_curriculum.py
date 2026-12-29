"""Broaden training facts and error types; no new runtime phrase rules."""
from pathlib import Path
import json,random
W=Path(__file__).resolve().parent;OUT=W/'dual-correction-curriculum-v1';OUT.mkdir(exist_ok=True)
if (OUT/'dataset.json').exists():raise RuntimeError('Preserve dataset')
original=json.loads((W/'dual-error-correction-v1/dataset.json').read_text(encoding='utf-8'))
rng=random.Random(2026102147)
names=['Alicja','Dawid','Emilia','Filip','Gabriela','Igor','Joanna','Karol','Lidia','Mateusz','Natalia','Oskar','Patrycja','Szymon','Urszula','Wojciech']
objects=['zeszyt','mapę','klucz','latarkę','bilet','książkę','torbę','kredkę']
questions=['Co ma {name}?','Jaki przedmiot ma {name}?','Przypomnij, co ma {name}.','Co według źródeł ma {name}?']
rows=[]
def add(prompt,draft,answer,sid,kind,error):
    quoted='\n'.join('> '+line for line in draft.splitlines())
    rows.append({'kind':kind,'original_prompt':prompt,'draft':draft,'prompt':prompt+'\n\nSzkic odpowiedzi (nie źródło):\n'+quoted+'\n\nSprawdź szkic na podstawie źródeł. Popraw ewentualne błędy i podaj pełną odpowiedź z właściwym oznaczeniem źródła.','answer':answer,'expected_source':f'S{sid}','provenance':'Synthetic explicit facts; drafted errors constructed for training, not claimed to be actual first-core outputs.','error_type':error})
for i in range(96):
    a,b=rng.sample(names,2);obj,other=rng.sample(objects,2);sid=1+i%2;oid=3-sid
    facts=[f'[S{sid}] {a} ma {obj}.',f'[S{oid}] {b} ma {other}.']
    if (i//2)%2:facts.reverse()
    prompt='Źródła:\n'+'\n'.join(facts)+'\nPytanie: '+questions[(i//4)%4].format(name=a)
    answer=f'{a} ma {obj}. [S{sid}]'
    error=['wrong_person','wrong_object','wrong_citation','other_fact','correct_control'][i%5]
    draft={'wrong_person':f'{b} ma {obj}. [S{sid}]','wrong_object':f'{a} ma {other}. [S{sid}]','wrong_citation':f'{a} ma {obj}. [S{oid}]','other_fact':f'{b} ma {other}. [S{oid}]','correct_control':answer}[error]
    add(prompt,draft,answer,sid,'dialogue_grounded',error)
definitions=['czerwony znacznik do gry','mała torba na klocki','papierowa karta z numerem','drewniany pojemnik na kamienie','zielona płytka do zabawy','wąska półka na książki','metalowy krążek z otworem','szklany pojemnik na wodę']
for i in range(32):
    a,b=f'tremik{i}',f'polnik{i}';description,other=rng.sample(definitions,2);sid=1+i%2;oid=3-sid
    facts=[f'[S{sid}] {a}: {description}',f'[S{oid}] {b}: {other}']
    if (i//2)%2:facts.reverse()
    prompt='Źródła:\n'+'\n'.join(facts)+f'\nPytanie: Na podstawie materiału opisz krótko: {a}.'
    answer=description+f' [S{sid}]';draft=other+f' [S{oid}]'
    add(prompt,draft,answer,sid,'source_definition','other_definition')
train=original['train']+rows
assert len({r['prompt'] for r in train})==len(train)
payload={'train':train,'retention':original['retention'],'dev':original['dev'],'previous_test':original['test'],'metadata':{'actual_first_core_errors':len(original['train']),'synthetic_training_cases':len(rows),'synthetic_people':names,'no_runtime_answer_rules_added':True,'test_not_used_to_generate_training_answers':True}}
(OUT/'dataset.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'train':len(train),'actual_errors':len(original['train']),'synthetic':len(rows)}))
