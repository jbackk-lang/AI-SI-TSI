"""Counterfactual state checks using actual learned reading decisions."""
import json,torch
from pathlib import Path
from conversation_frame_reader import ConversationFrameReader
from unified_conversation import fresh_state,update_state,semantic_context
W=Path(__file__).resolve().parent;R=W/'language-foundation-20261024-v1/history-dependent-1'
torch.set_num_threads(1)
reader=ConversationFrameReader(R/'reader-training-v3/reader.pt');rows=[]
def apply(state,text):
 decision=reader.read(text);return update_state(state,text,decision),decision
for hour in (6,8,17,22):
 state,first=apply(fresh_state(),f'Spotkanie jest o godzinie {hour}.')
 assert first['accepted'] and state['events'][-1]['value']==hour
 for distractor in ('Mam 2 książki.','Kupiłem 7 zeszytów.','Zapłaciłem 19 złotych.','W torbie są 4 jabłka.'):
  changed,decision=apply(state,distractor)
  ok=changed['events']==state['events'] and changed['uncertain']==[]
  rows.append(dict(kind='unrelated_quantity',hour=hour,text=distractor,reader=decision,correct=ok))
 changed,decision=apply(state,f'Zmień godzinę spotkania z {hour} na {hour+1}.')
 question=reader.read('Jaka była poprzednia godzina spotkania?')
 context=semantic_context(changed,question['goal']) if question['accepted'] else None
 ok=bool(context and any(f.get('temporal_role')=='previous' and f.get('value')==hour for f in context['facts']))
 rows.append(dict(kind='previous_time',hour=hour,reader=question,correct=ok))
 unchanged,decision=apply(state,'Nie zmieniaj godziny spotkania.')
 rows.append(dict(kind='negated_change',hour=hour,reader=decision,correct=unchanged['events']==state['events'] and not unchanged['uncertain']))
 ambiguous,decision=apply(state,f'Zmień godzinę spotkania z {hour+1} na {hour}.')
 rows.append(dict(kind='mismatched_old_value',hour=hour,reader=decision,correct=ambiguous['events']==state['events'] and bool(ambiguous['uncertain'])))
result=dict(correct=sum(r['correct'] for r in rows),total=len(rows),rows=rows,
    scope='State updates and typed temporal matrices; not a free-language response score')
(R/'state-scopes.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k!='rows'}),flush=True)
for row in rows:
 if not row['correct']:print(json.dumps(row,ensure_ascii=False),flush=True)
