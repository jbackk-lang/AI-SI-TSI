from pathlib import Path
import json
from types import SimpleNamespace
from unified_conversation import fresh_state
from packed_memory_conversation import PackedMemoryConversation
from packed_conversation_memory import encode,decode
from ternary_memory_word import unpack
W=Path(__file__).resolve().parent;R=W/'ternary-memory-training-20261024';rows=[]
class Reader:
 def read(self,text):return dict(goal='reset' if text=='RESET' else 'other',accepted=True,bindings={})
class Runtime:
 conversation_current_query=True;tokenizer=None
 def __init__(self):self.decoder=SimpleNamespace(condition_memory=lambda *a:None);self.calls=[]
 def answer(self,text,**kwargs):
  self.calls.append(kwargs);return dict(text='Próba.',ended_with_eos=True,ternary_memory_input=kwargs.get('memory_word') is not None)
runtime=Runtime();conversation=PackedMemoryConversation(runtime,Reader())
for status in ('T','F','U'):
 state=fresh_state();state.pop('relational');states=[dict(actor='T',relation='T',object='T',value=status)]
 state['packed_relational_memory']=encode([{'source':'Ola ma niebieski plecak.'}],states)
 reply,updated=conversation.reply('Jaki kolor ma plecak Oli?',state)
 assert unpack(runtime.calls[-1]['memory_word']).value==status
 assert reply['unified_conversation']['packed_memory']['truth_conditioning_used']
 assert decode(updated['packed_relational_memory'])[1]==states
 rows.append(dict(status=status,forwarded=True,preserved=True))
reply,updated=conversation.reply('RESET',updated)
assert runtime.calls[-1].get('memory_word') is None and decode(updated['packed_relational_memory'])[0]==[]
result=dict(truth_statuses=rows,reset_drops_active_truth_input=True,passed=True)
(R/'forwarding-checks.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result))
