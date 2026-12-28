from pathlib import Path
import copy,json
from types import SimpleNamespace
from packed_conversation_memory import encode,decode,freeze,digest
from packed_memory_conversation import PackedMemoryConversation
from unified_conversation import fresh_state
W=Path(__file__).resolve().parent;R=W/'packed-memory-20261024';R.mkdir(exist_ok=True);checks=[]
def check(name,value):checks.append(dict(name=name,passed=bool(value)));assert value,name
frames=[dict(actor=f'osoba-{i}',action='ma',object='plecak',value=f'{i}/7',source=f'Informacja użytkownika {i}.') for i in range(600)]
states=[dict(actor='T',relation='F' if i%2 else 'T',object='T',value='U') for i in range(600)]
record=encode(frames,states);restored,tags=decode(record)
check('600_frames_lossless_across_pages',restored==frames)
check('600_role_tags_lossless',tags==states)
check('fractions_stay_exact',all(f['value']==f'{i}/7' for i,f in enumerate(restored)))
snapshot=freeze(record);record['frames'][0]['actor']='inna osoba'
check('answer_snapshot_independent',snapshot.restore()[0][0]['actor']=='osoba-0')
try:decode(record)
except ValueError:check('modified_source_detected',True)
else:check('modified_source_detected',False)
bad=encode(frames[:1],states[:1]);import base64
bad['words']=base64.b64encode((0b11<<8).to_bytes(2,'little')).decode();bad['sha256']=digest({k:v for k,v in bad.items() if k!='sha256'})
try:decode(bad)
except ValueError:check('reserved_truth_tag_rejected',True)
else:check('reserved_truth_tag_rejected',False)
class Reader:
 def read(self,text):return dict(goal='other',accepted=True,bindings={})
class Runtime:
 conversation_current_query=True;tokenizer=None
 def __init__(self):self.seen=[]
 def answer(self,text,**kwargs):
  self.seen.append((text,kwargs));return dict(text='Odpowiedź próbna.',ended_with_eos=True)
runtime=Runtime();conversation=PackedMemoryConversation(runtime,Reader())
s=fresh_state();s['packed_relational_memory']=encode(frames[:3],states[:3]);s.pop('relational')
original=copy.deepcopy(s);response,new=conversation.reply('Co ma osoba-0? ',s)
check('source_state_unchanged',s==original)
check('model_received_source',frames[0]['source'] in runtime.seen[-1][0])
check('no_assistant_output_saved_as_fact',decode(new['packed_relational_memory'])[0]==frames[:3])
check('F_U_not_promoted_by_generation',decode(new['packed_relational_memory'])[1]==states[:3])
check('only_one_persistent_relational_store','relational' not in new)
response2,new2=conversation.reply('Powtórz pytanie.',new)
check('second_turn_restores_same_facts',decode(new2['packed_relational_memory'])[0]==frames[:3])
check('statuses_survive_repeated_turns',decode(new2['packed_relational_memory'])[1]==states[:3])
check('each_turn_gets_frozen_snapshot',response2['unified_conversation']['packed_memory']['snapshot_held_until_answer_end'])
result=dict(correct=sum(c['passed'] for c in checks),total=len(checks),checks=checks,production_changed=False)
(R/'integration-checks.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in result.items() if k!='checks'}))
