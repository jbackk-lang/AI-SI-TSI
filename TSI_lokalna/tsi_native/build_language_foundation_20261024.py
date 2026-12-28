"""Offline authored and grammar-checked Polish sentence curriculum.

Grammar templates are teaching data only; runtime answers still come from NN.
Whole source families are separated from held-out combinations.
"""
from pathlib import Path
import hashlib,json,sys,torch,itertools
W=Path(__file__).resolve().parent;APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));R=W/'language-foundation-20261024-v1';R.mkdir(exist_ok=True)
sys.path.append(str(APP));torch.set_num_threads(1)
from language_service import LanguageService
from meaning_solver import MeaningSolver
from unified_conversation import fresh_state,update_state,prompt_for
from conversation_frame_reader import ConversationFrameReader
reader=ConversationFrameReader(W/'unified-conversation-20261024-v3/reader.pt')
solver=MeaningSolver(LanguageService(APP).morphology())
train=[];held=[];rejected=[]

def prepare(text,answer,family,stage,kind,split='train',history=None):
    state=fresh_state()
    if history:state['turns']=history
    observed=reader.read(text);state=update_state(state,text,observed)
    goal=observed['goal'] if observed['accepted'] else 'other'
    prompt,_=prompt_for(state,text,goal)
    row=dict(prompt=prompt,user=text,answer=answer,family=family,stage=stage,kind=kind,reader_decision=observed)
    (train if split=='train' else held).append(row)

basics=[
 ('Cześć!','Cześć! O czym chcesz porozmawiać?'),
 ('Dzień dobry.','Dzień dobry! W czym mogę pomóc?'),
 ('Mam ochotę pogadać.','Chętnie porozmawiam. Co cię interesuje?'),
 ('Nie rozumiem.','Który fragment mam wyjaśnić?'),
 ('Dziękuję.','Proszę bardzo.'),
 ('Napisz jedno zdanie o lesie.','W lesie rosną drzewa.'),
 ('Napisz dwa zdania o deszczu.','Deszcz stukał o parapet. Ulica powoli pustoszała.'),
 ('Czy wiesz, gdzie jest mój klucz?','Nie znam położenia twojego klucza. Gdzie widziałeś go ostatnio?'),
]
for i,(text,answer) in enumerate(basics):prepare(text,answer,f'foundation-social-{i}',0,'authored_short_dialogue')
for i,(text,answer) in enumerate([
 ('Hej! O czym moglibyśmy porozmawiać?','Możemy porozmawiać o książkach, pomysłach albo codziennych sprawach. Co wybierasz?'),
 ('Napisz krótko o lesie.','W lesie rosną drzewa.'),
 ('Opisz deszcz w dwóch prostych zdaniach.','Deszcz padał na pustą ulicę. Krople stukały o parapet.'),
 ('Zgubiłem klucz. Wiesz gdzie?','Nie wiem, gdzie jest klucz. Gdzie miałeś go ostatnio?'),
]):prepare(text,answer,f'foundation-social-held-{i}',0,'authored_short_dialogue','held_out')

actors=['Anna','Ewa','Ola'];recipients=['Markowi','Piotrowi','Adamowi']
objects=[('książkę','książki'),('klucz','klucza'),('list','listu')]
verbs=['daje','wysyła','oddaje']
combinations=list(itertools.product(actors,verbs,objects,recipients,(False,True)))
combinations += [('Maria',v,('mapę','mapy'),'Janowi',n) for v in verbs for n in (False,True)]
for actor,verb,obj,recipient,negative in combinations:
    object_surface=obj[1] if negative else obj[0];predicate=('nie ' if negative else '')+verb
    sentence=f'{actor} {predicate} {object_surface} {recipient}.'
    matrix=solver.analyze(sentence)
    if not matrix['complete'] or len(matrix['frames'])!=1 or matrix['conflicts']:
        rejected.append(dict(sentence=sentence,reason=matrix['unparsed']));continue
    frame=matrix['frames'][0]
    if frame['negated']!=negative:
        rejected.append(dict(sentence=sentence,reason='polarity mismatch'));continue
    family=hashlib.sha256(sentence.encode()).hexdigest()[:16]
    split='held_out' if actor=='Maria' else 'train'
    examples=[
      (f'Zapisz pełne zdanie: {sentence}',sentence,'complete_sentence'),
      (f'Ułóż zdanie. Wykonawca: {actor}; czynność: {predicate}; przedmiot: {object_surface}; odbiorca: {recipient}.',sentence,'roles_to_sentence'),
      (f'Przeczytaj: {sentence}\nOdpowiedz pełnym zdaniem: Komu {actor} {predicate} {object_surface}?',sentence,'answer_in_full_sentence')]
    for text,answer,kind in examples:prepare(text,answer,family,1,kind,split)

# A small authored-only portion of the existing audited corpus. No downloaded
# conversations or web-training rows are reused in this curriculum.
curated=json.loads((W/'open-dialogue-2026-10-21/curated.json').read_text(encoding='utf-8'))
imported=0
for row in curated['train']:
    if row.get('kind')!='authored_dialogue' or not row.get('source','').startswith('Authored teaching'):continue
    if 'Użytkownik:' in row['prompt'] or row['prompt']=='Napisz dwa zdania o deszczu.':continue
    prepare(row['prompt'],row['answer'],'old-authored-'+row['tree_id'],2,'audited_authored_dialogue');imported+=1
assert len({r['prompt'] for r in train})==len(train),'Duplicate or conflicting training prompts'
assert not {r['prompt'] for r in train}&{r['prompt'] for r in held}
assert not {r['family'] for r in train}&{r['family'] for r in held}
result=dict(train=train,held_out=held)
(R/'dataset.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
(R/'rejected-grammar.json').write_text(json.dumps(rejected,ensure_ascii=False,indent=2),encoding='utf-8')
report=dict(training_examples=len(train),held_out_examples=len(held),stage_counts={str(s):sum(r['stage']==s for r in train) for s in (0,1,2)},
    grammar_validated_families=len({r['family'] for r in train if r['stage']==1}),rejected_families=len(rejected),
    imported_authored_only=imported,network_access=False,web_training_rows_used=False,
    reader_matched_inputs=True,held_out_family_separation=True,
    scope='Synthetic grammar families plus authored dialogues; not hundreds of independent conversational topics')
(R/'dataset-report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report),flush=True)
