from pathlib import Path
import hashlib,json,torch
from ternary_readout_decoder import restore_readout
from conversation_frame_reader import ConversationFrameReader
from packed_memory_conversation import PackedMemoryConversation
from packed_conversation_memory import encode
from unified_conversation import fresh_state
W=Path(__file__).resolve().parent;R=W/'hybrid-memory-20261024/trained-readout-v2'
torch.set_num_threads(2);record=json.loads((R/'result.json').read_text());path=R/'candidate.pt'
assert hashlib.sha256(path.read_bytes()).hexdigest()==record['sha256']
runtime,guard=restore_readout(torch.load(path,map_location='cpu',weights_only=True))
conversation=PackedMemoryConversation(runtime,ConversationFrameReader(W/'language-foundation-20261024-v1/history-memory-2/reader.pt'),guard)
held=json.loads((W/'ternary-memory-rehearsal-20261024/data.json').read_text(encoding='utf-8'))['held_out'];rows=[]
for index in (1,2,4,5):
 case=held[index];state=fresh_state();state.pop('relational');state['turns']=[dict(user=case['source'],assistant='Przyjąłem informację.')]
 state['packed_relational_memory']=encode([{'source':case['source']}],[dict(actor='T',relation='T',object='T',value=case['status'])])
 reply,_=conversation.reply(case['question'],state,max_new_tokens=64)
 row=dict(case=index,status=case['status'],expected=case['answer'],answer=reply['answer'],exact=reply['answer']==case['answer']);rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
before=json.loads((W/'hybrid-memory-20261024/neural-trained/result.json').read_text())['source_present_compatibility']['exact']
guard.verify();result=dict(before=before,after=sum(r['exact'] for r in rows),total=len(rows),answers=rows,
 no_exact_regression=sum(r['exact'] for r in rows)>=before,all_T_or_absent_status_path_unchanged=record['all_T_or_absent_status_path_unchanged'],production_changed=False)
(R/'compatibility.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in result.items() if k!='answers'}),flush=True)
