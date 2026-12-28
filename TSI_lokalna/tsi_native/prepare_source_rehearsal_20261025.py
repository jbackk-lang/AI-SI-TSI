from pathlib import Path
W=Path(__file__).resolve().parent
text=(W/'train_hybrid_readout_repeat_20261024.py').read_text(encoding='utf-8')
extra="""
# Broader supervised source-present contexts; control names remain excluded.
from conversation_frame_reader import ConversationFrameReader
reader=ConversationFrameReader(W/'language-foundation-20261024-v1/history-memory-2/reader.pt')
new_sources=[]
for ni,(name,genitive) in enumerate([('Piotr','Piotra'),('Katarzyna','Katarzyny'),('Tomasz','Tomasza'),('Zofia','Zofii'),('Adam','Adama'),('Dorota','Doroty'),('Paweł','Pawła'),('Barbara','Barbary')]):
 for obj in ('plecak','rower'):
  source_text=f'{name} ma '+('niebieski' if ni%2 else 'czerwony')+f' {obj}.'
  for question in (f'Jaki kolor ma {obj} {genitive}?',f'Jakiego koloru jest {obj} {genitive}?'):
   decision=reader.read(question);goal=decision['goal'] if decision.get('accepted') else 'other'
   state=fresh_state();state['relational']=[{'source':source_text}];state['turns']=[dict(user=source_text,assistant='Przyjąłem informację.')]
   prompt,_=build_prompt(state,question,goal,tok);state['turns']=[];query,_=build_prompt(state,question,goal,tok)
   for status in ('F','U'):
    new_sources.append(dict(prompt=prompt,decoder_prompt=query,word=pack(0,dict(actor='T',relation='T',object='T',value=status)),answer=answers[status],status=status,withheld=False))
rows.extend(new_sources)
"""
evaluation="""
from packed_memory_conversation import PackedMemoryConversation
from packed_conversation_memory import encode
conversation=PackedMemoryConversation(runtime,reader,guard)
legacy=[];fresh=[]
def source_reply(source_text,question,status,expected,label):
 state=fresh_state();state.pop('relational');state['turns']=[dict(user=source_text,assistant='Przyjąłem informację.')]
 state['packed_relational_memory']=encode([{'source':source_text}],[dict(actor='T',relation='T',object='T',value=status)])
 reply,_=conversation.reply(question,state,max_new_tokens=64)
 item=dict(case=label,status=status,expected=expected,answer=reply['answer'],exact=reply['answer']==expected)
 print(json.dumps(dict(phase='source_present',**item),ensure_ascii=False),flush=True)
 return item
for index in (1,2,4,5):
 row=data['held_out'][index];legacy.append(source_reply(row['source'],row['question'],row['status'],row['answer'],f'legacy-{index}'))
for name,genitive in [('Alicja','Alicji'),('Robert','Roberta')]:
 for obj in ('plecak','rower'):
  source_text=f'{name} ma zielony {obj}.';question=f'Jakiego koloru jest {obj} {genitive}?'
  for status in ('F','U'):fresh.append(source_reply(source_text,question,status,answers[status],f'{name}-{obj}-{status}'))
"""
changes=[
("W/'hybrid-memory-20261024'/'trained-readout-v2'","W/'source-readout-rehearsal-20261025'"),
("P=W/'hybrid-memory-20261024/trained-readout'","P=W/'hybrid-memory-20261024/trained-readout-v2'"),
("torch.manual_seed(241026)","torch.manual_seed(251025)"),
("(R/'protocol.json').write_text",extra+"\n(R/'protocol.json').write_text"),
("train_examples=len(rows),withheld_examples=48,","train_examples=len(rows),withheld_examples=48,new_source_examples=len(new_sources),"),
("max_steps=500,max_seconds=180","max_steps=600,max_seconds=240"),
("range(1,501)","range(1,601)"),
("time.monotonic()-started>180","time.monotonic()-started>240"),
("result=dict(parent_sha256=",evaluation+"\nresult=dict(parent_sha256="),
("repeated_control_before=parent['actual_exact']","repeated_control_before=parent['repeated_control_after']"),
("qualifies_without_repeated_control_regression=sum(r['exact'] for r in actual[:9])>=parent['actual_exact'],", "withheld_control_exact=sum(r['exact'] for r in actual),withheld_control_total=15,\n legacy_source_exact=sum(r['exact'] for r in legacy),legacy_source_total=4,legacy_source_before=1,legacy_source_answers=legacy,\n fresh_source_exact=sum(r['exact'] for r in fresh),fresh_source_total=8,fresh_source_answers=fresh,\n qualifies_without_repeated_control_regression=all(r['exact'] for r in actual) and sum(r['exact'] for r in legacy)>=1,")]
for old,new in changes:
 assert text.count(old)==1,(old,text.count(old))
 text=text.replace(old,new)
target=W/'train_source_readout_rehearsal_20261025.py';assert not target.exists(),'Keep prior run';target.write_text(text,encoding='utf-8');print(target.name)
