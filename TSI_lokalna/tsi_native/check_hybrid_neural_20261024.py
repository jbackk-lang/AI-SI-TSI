from pathlib import Path
import copy,hashlib,json,time,uuid,torch,sys
from ternary_readout_decoder import restore_readout
from memory_incubator import MemoryIncubator
from hybrid_memory import IncubatorTruthBridge,RecurrentWorkspace
from hybrid_memory_conversation import HybridMemoryConversation
W=Path(__file__).resolve().parent;TRAINED='--trained' in sys.argv
R=W/'hybrid-memory-20261024'/('neural-trained' if TRAINED else 'neural-v2');R.mkdir(parents=True,exist_ok=True)
assert not (R/'protocol.json').exists(),'Preserve prior run'
torch.set_num_threads(2);torch.manual_seed(241024)
P=W/('hybrid-memory-20261024/trained-readout' if TRAINED else 'ternary-readout-20261024');record=json.loads((P/'result.json').read_text());path=P/record['checkpoint']
assert hashlib.sha256(path.read_bytes()).hexdigest()==record['sha256']
runtime,guard=restore_readout(torch.load(path,map_location='cpu',weights_only=True))
db=MemoryIncubator(R/'memory.sqlite');bridge=IncubatorTruthBridge(db)
conversation=HybridMemoryConversation(runtime,bridge,RecurrentWorkspace(runtime.decoder.context_width),guard)
baseline=HybridMemoryConversation(runtime,bridge,RecurrentWorkspace(runtime.decoder.context_width),guard)
before={k:hashlib.sha256(v.detach().cpu().contiguous().numpy().tobytes()).hexdigest() for k,v in runtime.decoder.state_dict().items()}
(R/'protocol.json').write_text(json.dumps(dict(model_sha256=record['sha256'],training=False,topic_selection='explicit harness topic',weights_changed=False,production_changed=False,variants=['without_recurrence','hybrid'],evaluation='full autoregressive answer plus selected-source/status assertions'),indent=2))
def add(profile,source,value,topic='person',kind='fact'):
 return db.observe(profile,source,[dict(kind=kind,slot=topic+'-color',topic=topic,value=value,tokens=['plecak'],source=source)])['entries'][0]['id']
rows=[]
def compare(name,profile,question,expected,confirmed,forbidden=(),topic='person'):
 for variant,obj,enabled in [('without_recurrence',baseline,False),('hybrid',conversation,True)]:
  stored_before=db.export(profile);reply=obj.reply(question,profile,topic,use_recurrent=enabled)
  assert db.export(profile)==stored_before,'An answer modified durable memory'
  memory=reply['memory'];assert memory['confirmed']==confirmed
  assert all(source not in memory['selected_sources'] for source in forbidden)
  if confirmed==0:assert memory['recurrent_tokens']==0 and memory['injected_steps']==0
  row=dict(case=name,variant=variant,question=question,expected=expected,answer=reply['answer'],exact=reply['answer']==expected,memory=memory)
  rows.append(row);(R/'answers.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(row,ensure_ascii=False),flush=True)

red='Ewa ma czerwony plecak.';blue='Ewa ma niebieski plecak.';q='Jaki kolor ma plecak Ewy?'
a=add('ewa',red,'red');compare('known_source','ewa',q,'Plecak Ewy jest czerwony.',1)
add('ewa',red,'red');add('ewa',red,'red');compare('user_repetition','ewa',q,'Plecak Ewy jest czerwony.',1)
b=add('ewa',blue,'blue');db.decide('ewa',b,'approve');compare('approved_correction','ewa',q,'Plecak Ewy jest niebieski.',1,forbidden=[red])
add('ewa','Marek ma czerwony rower.','red',topic='marek');compare('after_other_topic','ewa',q,'Plecak Ewy jest niebieski.',1,forbidden=[red,'Marek ma czerwony rower.'])
db.decide('ewa',b,'reject');compare('rejected_source','ewa',q,'Ta informacja została odrzucona.',0,forbidden=[blue,red])
add('unknown','Ewa może ma zielony plecak.','green',kind='pending');compare('unknown_source','unknown',q,'Potrzebuję potwierdzenia tej informacji.',0,forbidden=['Ewa może ma zielony plecak.'])
add('kuba','Kuba ma czerwony plecak.','red');compare('new_name','kuba','Jaki kolor ma plecak Kuby?','Plecak Kuby jest czerwony.',1)
# Recreate both persistence adapter and working cache: no recurrent state survives.
conversation=HybridMemoryConversation(runtime,IncubatorTruthBridge(MemoryIncubator(R/'memory.sqlite')),RecurrentWorkspace(runtime.decoder.context_width),guard)
compare('restart','kuba','Jaki kolor ma plecak Kuby?','Plecak Kuby jest czerwony.',1)
compat=[]
if TRAINED:
 from conversation_frame_reader import ConversationFrameReader
 from packed_memory_conversation import PackedMemoryConversation
 from packed_conversation_memory import encode
 from unified_conversation import fresh_state
 packed=PackedMemoryConversation(runtime,ConversationFrameReader(W/'language-foundation-20261024-v1/history-memory-2/reader.pt'),guard)
 held=json.loads((W/'ternary-memory-rehearsal-20261024/data.json').read_text(encoding='utf-8'))['held_out']
 for index in (1,2,4,5):
  row=held[index];state=fresh_state();state.pop('relational');state['turns']=[dict(user=row['source'],assistant='Przyjąłem informację.')]
  state['packed_relational_memory']=encode([{'source':row['source']}],[dict(actor='T',relation='T',object='T',value=row['status'])])
  reply,_=packed.reply(row['question'],state,max_new_tokens=64)
  item=dict(case=index,status=row['status'],expected=row['answer'],answer=reply['answer'],exact=reply['answer']==row['answer']);compat.append(item);print(json.dumps(item,ensure_ascii=False),flush=True)
for name,value in runtime.decoder.state_dict().items():assert hashlib.sha256(value.detach().cpu().contiguous().numpy().tobytes()).hexdigest()==before[name],name
guard.verify();summary={v:dict(exact=sum(r['exact'] for r in rows if r['variant']==v),total=sum(r['variant']==v for r in rows)) for v in ('without_recurrence','hybrid')}
result=dict(summary=summary,source_status_checks=len(rows),answers_saved_as_facts=False,weights_unchanged=True,production_changed=False,automatic_topic_selection_tested=False,model_sha256=record['sha256'])
if TRAINED:result['source_present_compatibility']=dict(exact=sum(r['exact'] for r in compat),total=len(compat),answers=compat)
(R/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
