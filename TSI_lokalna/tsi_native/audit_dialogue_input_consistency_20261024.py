"""Find training/serving goal mismatches; do not count oracle-goal replies as success."""
import json,torch
from conversation_frame_reader import ConversationFrameReader
from unified_conversation_runtime import W,load_variant
torch.set_num_threads(1)
R=W/'unified-conversation-20261024-v2'
reader=ConversationFrameReader(W/'unified-conversation-reader-20261024-v2/reader.pt')
examples=json.loads((R/'generator-data.json').read_text(encoding='utf-8'))['train']
rows=[]
for row in examples:
    text=row['prompt'].rsplit('Użytkownik: ',1)[1]
    goal=row['prompt'].split('Cel: ',1)[1].split('.',1)[0]
    decision=reader.read(text);actual=decision['goal'] if decision['accepted'] else 'other'
    rows.append(dict(user=text,training_goal=goal,serving_goal=actual,reader=decision,matching=goal==actual))
report=dict(total=len(rows),goal_matches=sum(r['matching'] for r in rows),rows=rows,
    issue='Generator teaching used annotated goal; serving uses accepted learned goal. Failed acceptance changes the prompt before generation.',
    qualification=False)
(R/'input-consistency.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
variant,record=load_variant(run='unified-conversation-20261024-v2')
target=next(r for r in examples if r['prompt'].endswith('Użytkownik: Cześć!'))
answer=variant.runtime.answer(target['prompt'],max_new_tokens=72)
report['diagnostic_annotated_goal_only']=dict(prompt=target['prompt'],answer=answer,
    not_normal_inference=True,not_counted_as_conversation_success=True)
(R/'input-consistency.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(total=report['total'],goal_matches=report['goal_matches'],annotated_goal_answer=answer['text']),ensure_ascii=False),flush=True)
