"""Context combinations of mastered exercises, separated by whole turn pair."""
import hashlib,json,torch
from tokenizers import Tokenizer
from unified_conversation import fresh_state,update_state,prompt_for
from conversation_frame_reader import ConversationFrameReader
from pathlib import Path
W=Path(__file__).resolve().parent;R=W/'language-foundation-20261024-v1/run-2'
record=json.loads((R/'generator-result.json').read_text(encoding='utf-8'))
checkpoint=R/record['checkpoint'];assert hashlib.sha256(checkpoint.read_bytes()).hexdigest()==record['sha256']
cp=torch.load(checkpoint,weights_only=True,map_location='cpu');tok=Tokenizer.from_str(cp['tokenizer_json'])
torch.set_num_threads(1);reader=ConversationFrameReader(R/'reader.pt')
core=[r for r in json.loads((R.parent/'dataset.json').read_text(encoding='utf-8'))['train'] if r['stage']==0]
train=[];held=[]
for i,previous in enumerate(core):
    for j,current in enumerate(core):
        state=update_state(fresh_state(),previous['user'],reader.read(previous['user']))
        state['turns']=[dict(user=previous['user'],assistant=previous['answer'])]
        decision=reader.read(current['user']);state=update_state(state,current['user'],decision)
        goal=decision['goal'] if decision['accepted'] else 'other'
        prompt,budget=prompt_for(state,current['user'],goal,tok)
        assert budget['retained_turns']==1 and not budget['omitted_whole_turns']
        row=dict(prompt=prompt,answer=current['answer'],user=current['user'],history=state['turns'],
            family=f'context-pair-{i}-{j}',stage=2,kind='two_turn_context',reader_decision=decision,
            parent_training_exercise=i,current_training_exercise=j)
        (held if j==(i+3)%len(core) else train).append(row)
assert len(train)==56 and len(held)==8
assert not {r['prompt'] for r in train}&{r['prompt'] for r in held}
result=dict(train=train,held_out=held,scope='Known wording in unseen two-turn combinations; does not measure new vocabulary',
    protected_examples_reference='protected56.json',trained_on_these_contexts=False)
(R/'next-context-curriculum.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(training_contexts=56,held_out_contexts=8,silent_truncations=0,source_answers_verified_in_previous_phase=True,trained=False)),flush=True)
