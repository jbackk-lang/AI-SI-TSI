"""Prepare replay training with compositional temporal questions and topic contrasts."""
from pathlib import Path
W=Path(__file__).resolve().parent
source=(W/'train_history_reader_20261024.py').read_text(encoding='utf-8')
source=source.replace("history-dependent-1/reader-training'","history-dependent-1/reader-training-v2'")
source=source.replace("old=ConversationFrameReader(parent);cp=torch.load(parent,weights_only=True,map_location='cpu')",
 "old=ConversationFrameReader(parent);cp=torch.load(W/'language-foundation-20261024-v1/history-dependent-1/reader-training/checking.pt',weights_only=True,map_location='cpu')")
extra='''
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
'''
assert 'training=base[\'train\']+extra' in source
source=source.replace("training=base['train']+extra",extra+"\ntraining=base['train']+extra")
source=source.replace("def decision_key(d):return d['accepted'],d['goal'] if d['accepted'] else 'other',d['bindings']",
 "def decision_key(d):return d['goal'] if d['accepted'] else 'other'")
source=source.replace('and score>best_score:', 'and score>best_score:')
# Reader checkpoints remain proposals until real generator replies are checked.
source=source.replace('if core_ok and retained==len(old_qualified) and score>best_score:',
 'if retained==len(old_qualified) and score>best_score:')
source=source.replace('range(1,501)','range(1,301)').replace('max_updates=500','max_updates=300').replace('lr=.0003','lr=.00015')
target=W/'train_history_reader_continuation_20261024.py'
assert not target.exists(),'Preserve previous training preparation'
target.write_text(source,encoding='utf-8')
print('Prepared compositional reader continuation without using dialogue fixture wording.')
