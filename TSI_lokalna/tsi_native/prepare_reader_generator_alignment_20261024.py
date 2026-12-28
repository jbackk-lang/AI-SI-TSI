"""Prepare joint corrective training for a changed learned input reader."""
from pathlib import Path
W=Path(__file__).resolve().parent
code=(W/'train_joint_context_20261024.py').read_text(encoding='utf-8')
def replace(old,new):
 global code
 assert old in code,old
 code=code.replace(old,new,1)
replace("runtime,guard,parent=load_research_runtime('latest_trained')",'''from research_model_runtime import _restore_raw
parent_folder=DATA/'history-memory-2'
parent=json.loads((parent_folder/'generator-result.json').read_text(encoding='utf-8'))
parent['checkpoint']=str((parent_folder/parent['checkpoint']).relative_to(W))
assert hashlib.sha256((W/parent['checkpoint']).read_bytes()).hexdigest()==parent['sha256']
runtime,guard=_restore_raw(torch.load(W/parent['checkpoint'],weights_only=True,map_location='cpu'))
parent['qualified_on_protected_48']=True
''')
replace("assert len(core)==8 and len(anchors)==48",'''# Use the same learned reader that the candidate will actually run.
from conversation_frame_reader import ConversationFrameReader
from unified_conversation import fresh_state,prompt_for
reader=ConversationFrameReader(parent_folder/'reader.pt')
grammar=[]
for index,row in enumerate(core):
 decision=reader.read(row['user']);goal=decision['goal'] if decision['accepted'] else 'other'
 prompt,_=prompt_for(fresh_state(),row['user'],goal,tok)
 grammar.append(dict(prompt=prompt,answer=row['answer'],user=row['user'],reader_decision=decision,
                     history=[],current_training_exercise=index,kind='reader_generator_alignment'))
(R/'reader-alignment-data.json').write_text(json.dumps(grammar,ensure_ascii=False,indent=2),encoding='utf-8')
assert len(core)==8 and len(anchors)==48''')
replace("for name in ('reader.pt','reader-provenance.json'):shutil.copy2(W/'unified-conversation-20261024-v3-rehearsal'/name,R/name)",
"for name in ('reader.pt','reader-provenance.json'):shutil.copy2(parent_folder/name,R/name)")
replace("for group,lr in zip(optimizer.param_groups,[.000001,.00001,.0001,.00005]):group['lr']=lr",
"for group,lr in zip(optimizer.param_groups,[.0000001,.000002,.00003,.00003]):group['lr']=lr")
replace("previous=tok.encode(row['history'][-1]['assistant']).ids+[eos]",
"previous=tok.encode(row['history'][-1]['assistant'] if row.get('history') else row['answer']).ids+[eos]")
code=code.replace("previous=tok.encode(row['history'][-1]['assistant']).ids+[eos]",
 "previous=tok.encode(row['history'][-1]['assistant'] if row.get('history') else row['answer']).ids+[eos]")
replace("history_start=time.monotonic()",'''hard_rows=[row for row,proof in zip(grammar,initial_focus) if not proof['causal_greedy_exact']]
history_start=time.monotonic()''')
replace("key=index%len(core)","if hard_rows:return hard_rows[index%len(hard_rows)]\n    key=index%len(core)")
replace("if count<46 and not args.align_current:","if count==48 and learned==8 and focus_count==len(grammar):break\n        if count<46 and not args.align_current:")
replace("record['current_turn_alignment']=args.align_current", "record['reader_generator_alignment']=True\nrecord['current_turn_alignment']=args.align_current")
target=W/'train_reader_generator_alignment_20261024.py'
assert not target.exists(),'Preserve previous preparation'
target.write_text(code,encoding='utf-8')
print('Prepared full encoder+generator correction with pinned updated reader and 56 protected replies.')
