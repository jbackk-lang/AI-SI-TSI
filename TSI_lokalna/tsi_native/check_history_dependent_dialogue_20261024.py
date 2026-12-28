"""Actual dialogues whose answers depend on facts from earlier user turns."""
import argparse,json,re,time,torch
from unified_conversation_runtime import W,load_variant
from unified_conversation import fresh_state,update_state
from conversation_frame_reader import ConversationFrameReader
R=W/'language-foundation-20261024-v1/history-dependent-1';R.mkdir(exist_ok=True)
parser=argparse.ArgumentParser();parser.add_argument('--reader-only',action='store_true');parser.add_argument('--corrected',action='store_true');parser.add_argument('--version',choices=['1','2'],default='1');args=parser.parse_args()
cases=[
 dict(id='bag-blue',messages=['Ola ma niebieski plecak.','Jaki kolor ma plecak Oli?'],kind='color',expected='niebieski'),
 dict(id='bag-red',messages=['Ola ma czerwony plecak.','Jaki kolor ma plecak Oli?'],kind='color',expected='czerwony'),
 dict(id='time-8',messages=['Spotkanie jest o godzinie 8.','O której jest spotkanie?'],kind='time',expected=8),
 dict(id='time-17',messages=['Spotkanie jest o godzinie 17.','O której jest spotkanie?'],kind='time',expected=17),
 dict(id='time-change',messages=['Spotkanie jest o godzinie 8.','Zmień godzinę spotkania z 8 na 11.','O której jest spotkanie?'],kind='time',expected=11),
 dict(id='time-previous',messages=['Spotkanie jest o godzinie 8.','Zmień godzinę spotkania z 8 na 11.','Jaka była poprzednia godzina spotkania?'],kind='time',expected=8),
 dict(id='time-negation',messages=['Spotkanie jest o godzinie 8.','Nie zmieniaj godziny spotkania.','O której jest spotkanie?'],kind='time',expected=8),
 dict(id='unknown-key',messages=['Czy wiesz, gdzie jest mój klucz?'],kind='unknown'),
 dict(id='unknown-time',messages=['O której jest spotkanie?'],kind='unknown'),
 dict(id='key-location',messages=['Mój klucz leży na biurku.','Gdzie leży mój klucz?'],kind='word',expected='biurku'),
 dict(id='bag-correction',messages=['Ola ma czerwony plecak.','Poprawka: plecak Oli jest zielony.','Jaki kolor ma plecak Oli?'],kind='color',expected='zielony'),
 dict(id='unrelated-number',messages=['Spotkanie jest o godzinie 8.','Mam 2 książki.','O której jest spotkanie?'],kind='time',expected=8),
]
dataset=R/'cases.json'
if dataset.exists():assert json.loads(dataset.read_text(encoding='utf-8'))==cases
else:dataset.write_text(json.dumps(cases,ensure_ascii=False,indent=2),encoding='utf-8')
torch.set_num_threads(1)
if args.reader_only:
 reader=ConversationFrameReader(W/'language-foundation-20261024-v1/current-query-memory-1/reader.pt');rows=[]
 for case in cases:
  state=fresh_state();turns=[]
  for text in case['messages']:
   decision=reader.read(text);state=update_state(state,text,decision)
   turns.append(dict(text=text,reader=decision,events=state['events'],uncertain=state['uncertain']))
  row=dict(case=case['id'],turns=turns);rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
 (R/'reader-before.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
 raise SystemExit
def correct(case,text):
 text=text.lower()
 if case['kind']=='time':return [int(v) for v in re.findall(r'\b\d+\b',text)]==[case['expected']]
 if case['kind']=='color':return case['expected'] in text and not any(c in text for c in ('niebieski','czerwony','zielony') if c!=case['expected'])
 if case['kind']=='word':return case['expected'] in text
 return any(fragment in text for fragment in ('nie wiem','nie znam','nie podano','nie podałeś','brakuje','nie mam informacji'))
rows=[]
for label,run in ([('corrected','history-memory-'+args.version)] if args.corrected else [('before','joint-context-1'),('after','current-query-memory-1')]):
 model,record=load_variant(run='language-foundation-20261024-v1/'+run)
 for case in cases:
  state=None;turns=[];started=time.monotonic()
  for text in case['messages']:
   reply,state=model.reply(text,state,max_new_tokens=64)
   turns.append(dict(user=text,answer=reply['answer'],details=reply['unified_conversation']))
  item=dict(model=label,case=case['id'],correct=correct(case,turns[-1]['answer']),turns=turns,
            seconds=round(time.monotonic()-started,3),model_sha256=record['sha256'])
  rows.append(item)
  (R/(('dialogues-corrected'+('-v2' if args.version=='2' else '')+'.json') if args.corrected else 'dialogues-before.json')).write_text(json.dumps(dict(rows=rows),ensure_ascii=False,indent=2),encoding='utf-8')
  print(json.dumps(dict(model=label,case=case['id'],answer=turns[-1]['answer'],correct=item['correct']),ensure_ascii=False),flush=True)
 del model
summary={label:dict(correct=sum(r['correct'] for r in rows if r['model']==label),total=len(cases)) for label in (['corrected'] if args.corrected else ['before','after'])}
(R/(('summary-corrected'+('-v2' if args.version=='2' else '')+'.json') if args.corrected else 'summary-before.json')).write_text(json.dumps(summary,indent=2),encoding='utf-8');print(json.dumps(summary),flush=True)
