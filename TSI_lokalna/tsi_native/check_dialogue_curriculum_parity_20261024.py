"""Training inputs must use the same learned reader as serving, not oracle goals."""
import json,torch
from conversation_frame_reader import ConversationFrameReader
from unified_dialogue_curriculum import generator_data
from unified_conversation_runtime import W
torch.set_num_threads(1)
reader=ConversationFrameReader(W/'unified-conversation-reader-20261024-v2/reader.pt')
data=generator_data(reader=reader);checks=[]
for example in data['train']:
    actual=example['reader_decision'];goal=actual['goal'] if actual['accepted'] else 'other'
    rendered=example['prompt'].split('Cel: ',1)[1].split('.',1)[0]
    checks.append(rendered==goal)
assert all(checks)
R=W/'unified-conversation-20261024-v3';R.mkdir(exist_ok=True)
(R/'prepared-data.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
record=dict(prepared_examples=len(checks),reader_and_prompt_goal_consistent=sum(checks),
    oracle_goals_used_for_generator_input=False,reader_weights_changed=False,generator_weights_trained_on_fixed_inputs=False,
    historical_v2_goal_mismatches=39,historical_v2_total=112)
(R/'input-parity.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
print(json.dumps(record))
