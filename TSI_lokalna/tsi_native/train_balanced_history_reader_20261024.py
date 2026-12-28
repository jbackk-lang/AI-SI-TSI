"""Continue the learned reader with temporal/nontemporal contrasts and replay."""
import copy,hashlib,json,random,time,torch
from pathlib import Path
from torch.nn import functional as F
from conversation_frame_reader import FrameModel,ConversationFrameReader,features,tokens,GOALS,TAGS,LIMIT
from unified_dialogue_curriculum import row
W=Path(__file__).resolve().parent;R=W/'language-foundation-20261024-v1/history-dependent-1/reader-training-v3';R.mkdir(exist_ok=True)
assert not (R/'protocol.json').exists(),'Preserve completed or failed starts'
torch.set_num_threads(1);torch.manual_seed(241081);rng=random.Random(241081)
parent=W/'language-foundation-20261024-v1/current-query-memory-1/reader.pt'
old=ConversationFrameReader(parent);cp=torch.load(W/'language-foundation-20261024-v1/history-dependent-1/reader-training-v2/checking.pt',weights_only=True,map_location='cpu')
model=FrameModel();model.load_state_dict(cp['weights']);model.eval()
base=json.loads((W/'unified-conversation-reader-20261024-v2/data.json').read_text(encoding='utf-8'))
core=[r for r in json.loads((W/'language-foundation-20261024-v1/dataset.json').read_text(encoding='utf-8'))['train'] if r['stage']==0]
protected_texts=[r['user'] for r in core]
fixture=json.loads((R.parent/'cases.json').read_text(encoding='utf-8'))
excluded={t for c in fixture for t in c['messages']}
extra=[]
def add(text,goal,roles=()):
 if text not in excluded:extra.append(row(text,goal,roles))
for actor in ('Anna','Ewa','Marek','Piotr'):
 for n in (1,3,4,6,9,15):
  for text in (f'{actor} ma {n} zeszytów.',f'W torbie są {n} jabłka.',f'Kupiłem {n} długopisów.',f'Zapłaciłem {n} złotych.'):
   add(text,'other',['O'])
 for color in ('czerwony','niebieski','zielony'):
  add(f'{actor} ma {color} plecak.','other')
  add(f'Plecak osoby o imieniu {actor} ma kolor: {color}.','other')
for text in ('Podaj wcześniejszą godzinę zebrania.','O której było spotkanie przed zmianą?',
 'Jaka była wcześniejsza godzina?','Jaki był poprzedni termin zebrania?',
 'Przypomnij dawną godzinę spotkania.','Którą godzinę zmieniono?',
 'Podaj poprzednią godzinę spotkania.','Jaką godzinę mieliśmy ustaloną wcześniej?'):
 add(text,'ask_before')
for text in ('O której godzinie jest teraz zebranie?','Podaj obowiązującą godzinę spotkania.',
 'Na którą ustaliliśmy zebranie?','Kiedy zaczyna się spotkanie według obecnych ustaleń?'):
 add(text,'ask_now')
for text in ('Nie zmieniaj godziny zebrania.','Nie modyfikuj terminu spotkania.',
 'Zostaw obecną godzinę.','Obowiązująca godzina pozostaje ta sama.'):
 add(text,'no_change')
for n in (4,6,9,12,15,18,20):
 for text in (f'Zebranie jest o godzinie {n}.',f'Godzina spotkania to {n}.',f'Ustalam spotkanie na {n}.'):
  add(text,'state_set',['SET'])
for a,b in ((4,9),(6,12),(9,15),(12,18),(15,20)):
 for text in (f'Zmień termin zebrania z {a} na {b}.',f'Przesuń godzinę spotkania z {a} na {b}.'):
  add(text,'state_change',['OLD','NEW'])

for topic in ('spotkania','zebrania','konferencji','wizyty'):
 for adjective in ('poprzednia','wcześniejsza','dawna'):
  for lead in ('Jaka była','Która była'):
   add(f'{lead} {adjective} godzina {topic}?','ask_before')
 for adjective in ('poprzednią','wcześniejszą','dawną'):
  for lead in ('Podaj','Przypomnij'):
   add(f'{lead} {adjective} godzinę {topic}.','ask_before')
for name in ('Anny','Ewy','Marka','Piotra'):
 for item in ('plecak','zeszyt','samochód'):
  add(f'Jaki kolor ma {item} {name}?','relation')
  add(f'Gdzie jest {item} {name}?','relation')
for name in ('Anna','Ewa','Marek','Piotr'):
 for item in ('plecak','zeszyt','samochód'):
  add(f'Gdzie {name} ma {item}?','relation')

training=base['train']+extra
assert not ({r['text'] for r in extra}&excluded)
(R/'data.json').write_text(json.dumps(dict(train=training,new_examples=extra,old_held_out=base['held_out']),ensure_ascii=False,indent=2),encoding='utf-8')
def expected(r):
 bindings={}
 for word,tag in zip(tokens(r['text']),r['roles']):
  if tag!='O':bindings.setdefault(tag,[]).append(int(word))
 return bindings
def gold_correct(r,decision):return decision['accepted'] and decision['goal']==r['goal'] and decision['bindings']==expected(r)
old_qualified=[r for r in base['train']+base['held_out'] if gold_correct(r,old.read(r['text']))]
initial_core=[old.read(t) for t in protected_texts]
protection_texts=list(dict.fromkeys(protected_texts+[r['text'] for r in old_qualified]))
teacher={}
with torch.no_grad():
 for text in protection_texts:
  a,b=old.model(features(text)[None]);teacher[text]=(a.softmax(-1).clone(),b.softmax(-1).clone())
def encode(r):
 labels=torch.full((LIMIT,),-100,dtype=torch.long);labels[:len(r['roles'])]=torch.tensor([TAGS.index(t) for t in r['roles']])
 return features(r['text']),GOALS.index(r['goal']),labels
cached=[encode(r) for r in training];groups={g:[i for i,r in enumerate(training) if r['goal']==g] for g in GOALS}
protocol=dict(parent_sha256=hashlib.sha256(parent.read_bytes()).hexdigest(),new_training_examples=len(extra),
 previous_qualified_reader_examples=len(old_qualified),protected_generator_inputs=len(protected_texts),
 training='Existing GRU reader weights; numeric topic contrasts and previous-time wording; old examples and soft-target replay',
 generator_weights_changed=False,internet_training=False,default_deployed=False,max_updates=300)
protocol['numeric_role_weights']=[.2,2.,2.,2.,2.]
protocol['warm_start']='reader-training-v2/checking.pt'
(R/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8')
opt=torch.optim.AdamW(model.parameters(),lr=.0001,weight_decay=0);best=copy.deepcopy(model.state_dict());best_score=-1;best_step=0;logs=[];started=time.monotonic()
def decision_key(d):return d['goal'] if d['accepted'] else 'other'
for step in range(1,301):
 batch=[cached[rng.choice(groups[g])] for g in GOALS]
 batch+= [cached[len(base['train'])+rng.randrange(len(extra))] for _ in range(5)]
 x=torch.stack([r[0] for r in batch]);y=torch.tensor([r[1] for r in batch]);tags=torch.stack([r[2] for r in batch])
 a,b=model(x);loss=F.cross_entropy(a,y)+F.cross_entropy(b.flatten(0,1),tags.flatten(),weight=torch.tensor([.2,2.,2.,2.,2.]))
 for text in rng.sample(protection_texts,min(8,len(protection_texts))):
  a,b=model(features(text)[None]);ta,tb=teacher[text]
  valid=len(tokens(text));loss=loss+.5*F.kl_div(a.log_softmax(-1),ta,reduction='batchmean')
  loss=loss+.1*F.kl_div(b[:,:valid].log_softmax(-1),tb[:,:valid],reduction='batchmean')
 opt.zero_grad(set_to_none=True);loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.);opt.step()
 if step%50==0:
  temporary=R/'checking.pt';torch.save(dict(schema='tsi.dialogue.reader/1',weights=model.state_dict()),temporary)
  reader=ConversationFrameReader(temporary)
  core_ok=all(decision_key(reader.read(t))==decision_key(d) for t,d in zip(protected_texts,initial_core))
  retained=sum(gold_correct(r,reader.read(r['text'])) for r in old_qualified)
  score=sum(gold_correct(r,reader.read(r['text'])) for r in extra)
  entry=dict(step=step,new_correct=score,new_total=len(extra),core_decisions_preserved=core_ok,
             old_correct=retained,old_total=len(old_qualified),loss=round(float(loss.detach()),6))
  logs.append(entry);print(json.dumps(entry),flush=True)
  if retained==len(old_qualified) and score>best_score:
   best=copy.deepcopy(model.state_dict());best_score=score;best_step=step
model.load_state_dict(best);target=R/'reader.pt';torch.save(dict(schema='tsi.dialogue.reader/1',weights=model.state_dict()),target)
reader=ConversationFrameReader(target)
result=dict(**protocol,selected_step=best_step,new_correct=best_score,old_retained=sum(gold_correct(r,reader.read(r['text'])) for r in old_qualified),
            sha256=hashlib.sha256(target.read_bytes()).hexdigest(),seconds=round(time.monotonic()-started,2))
(R/'history.json').write_text(json.dumps(logs,indent=2),encoding='utf-8');(R/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result),flush=True)
