"""Same trained TSI, same conversations; plain versus packed memory transport."""
from pathlib import Path
import copy,hashlib,json,time,torch
from research_model_runtime import _restore_raw
from conversation_frame_reader import ConversationFrameReader
from unified_conversation import UnifiedConversation,fresh_state
from packed_memory_conversation import PackedMemoryConversation
from packed_conversation_memory import encode,decode
W=Path(__file__).resolve().parent;R=W/'packed-memory-20261024';P=W/'dialogue-evidence-20261024-v2'
torch.set_num_threads(2);record=json.loads((P/'result.json').read_text());path=P/record['checkpoint'];assert hashlib.sha256(path.read_bytes()).hexdigest()==record['sha256']
runtime,guard=_restore_raw(torch.load(path,weights_only=True,map_location='cpu'))
reader=ConversationFrameReader(W/'language-foundation-20261024-v1/history-memory-2/reader.pt')
plain=UnifiedConversation(runtime,reader,guard);packed=PackedMemoryConversation(runtime,reader,guard)
cases=json.loads((P/'data.json').read_text(encoding='utf-8'))['held_out'];rows=[]
for index in (0,1,4,5):
 case=cases[index];state=fresh_state();state['relational']=[{'source':case['source']}]
 state['turns']=[dict(user=case['source'],assistant='Przyjąłem informację.'),dict(user='Dzień dobry.',assistant='Dzień dobry! W czym mogę pomóc?')]
 metadata=[dict(actor='T',relation='T',object='T',value='U')]
 transported=copy.deepcopy(state);transported['packed_relational_memory']=encode(transported.pop('relational'),metadata)
 before=copy.deepcopy(transported);started=time.monotonic();a,_=plain.reply(case['question'],state,max_new_tokens=64);plain_seconds=time.monotonic()-started
 started=time.monotonic();b,updated=packed.reply(case['question'],transported,max_new_tokens=64);packed_seconds=time.monotonic()-started
 assert transported==before,'Input state mutated during an answer'
 assert a['answer']==b['answer'],'Lossless memory changed neural generation'
 frames,statuses=decode(updated['packed_relational_memory']);assert frames==state['relational'] and statuses==metadata
 assert a['unified_conversation']['generation']['encoder_memory_tokens']==b['unified_conversation']['generation']['encoder_memory_tokens']
 row=dict(case=index,source=case['source'],question=case['question'],expected=case['answer'],plain=a['answer'],packed=b['answer'],identical=a['answer']==b['answer'],exact=b['answer']==case['answer'],plain_seconds=round(plain_seconds,3),packed_seconds=round(packed_seconds,3),status_U_preserved=statuses[0]['value']=='U')
 rows.append(row);(R/'neural-rows.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(row,ensure_ascii=False),flush=True)
guard.verify();result=dict(cases=len(rows),identical=sum(r['identical'] for r in rows),plain_exact=sum(r['plain']==r['expected'] for r in rows),packed_exact=sum(r['exact'] for r in rows),weights_changed=False,production_changed=False,model_sha256=record['sha256'],rows=rows)
(R/'neural-checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in result.items() if k!='rows'}),flush=True)
