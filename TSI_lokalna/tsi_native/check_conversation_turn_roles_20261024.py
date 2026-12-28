"""Check turn markers against both actual tokenizers and preserve single-turn inputs."""
import json,torch
from research_model_runtime import W,load_research_runtime
from unified_conversation import fresh_state,prompt_for
torch.set_num_threads(1)
raw,_,_=load_research_runtime('latest_trained')
root=W/'language-foundation-20261024-v1'
data=json.loads((root/'dataset.json').read_text(encoding='utf-8'))
core=[r for r in data['train'] if r['stage']==0]
rows=json.loads((root/'run-2/next-context-curriculum.json').read_text(encoding='utf-8'))['train']
single=0
for row in core:
    state=fresh_state();text=row['user'];decision=row['reader_decision'];goal=decision['goal'] if decision['accepted'] else 'other'
    a,_=prompt_for(state,text,goal,raw.tokenizer)
    b,_=prompt_for(state,text,goal,raw.tokenizer,role_tokens=True)
    assert a==b==row['prompt'];single+=1
maximum=0
for row in rows:
    state=fresh_state();state['turns']=row['history'];d=row['reader_decision'];goal=d['goal'] if d['accepted'] else 'other'
    text,budget=prompt_for(state,row['user'],goal,raw.tokenizer,role_tokens=True)
    assert budget['retained_turns']==1 and budget['omitted_whole_turns']==0
    assert text.endswith('[USER] '+row['user'])
    for tokenizer in (raw.tokenizer,raw.encoders._tokenizer):
        ids=tokenizer.encode(text).ids
        assert ids.count(tokenizer.token_to_id('[USER]'))==2
        assert ids.count(tokenizer.token_to_id('[ASSISTANT]'))==1
        maximum=max(maximum,len(ids))
report=dict(single_turn_inputs_unchanged=single,training_contexts_verified=len(rows),actual_tokenizers_checked=2,
    markers_are_reserved_ids=True,maximum_prompt_tokens=maximum,held_out_used=False,default_enabled=False)
folder=root/'turn-role-alignment-1';folder.mkdir(exist_ok=True)
(folder/'turn-role-input-check.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report),flush=True)
