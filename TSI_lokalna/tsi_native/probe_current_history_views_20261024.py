"""Localize interference: vary decoder query and encoder memory, without training."""
import json,time,torch
from unified_conversation_runtime import W,load_variant
from unified_conversation import fresh_state,prompt_for
from source_role_groups import source_role_groups
torch.set_num_threads(1)
R=W/'language-foundation-20261024-v1/current-history-probe';R.mkdir(exist_ok=True)
conversation,record=load_variant(run='language-foundation-20261024-v1/joint-context-1')
raw=conversation.runtime;source=raw.encoders;decoder=raw.decoder;tok=raw.tokenizer;st=source._tokenizer
source.coupling_enabled=False;source.eval();decoder.eval()
cases=json.loads((R.parent/'run-2/next-context-curriculum.json').read_text(encoding='utf-8'))['held_out']
baseline=json.loads((R.parent/'joint-context-1/held-dialogues.json').read_text(encoding='utf-8'))['rows']
baseline=[r for r in baseline if r['model']=='after'];assert len(baseline)==8 and all(r['first_exact'] for r in baseline)
rows=[]
def encode(text,core):
    encoded=st.encode(text);ids=[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+encoded.ids+[st.token_to_id('[ASSISTANT]')]
    x=torch.tensor([ids]);groups=torch.tensor([source_role_groups(text,encoded)])
    h=core.represent(x,torch.tensor([len(ids)]),groups)[1]
    mask=torch.zeros(1,len(ids),dtype=torch.bool);mask[:,:2]=True;mask[:,-1]=True
    return h,mask
with torch.inference_mode():
    for case,baseline_row in zip(cases,baseline):
        state=fresh_state();state['turns']=case['history']
        decision=conversation.reader.read(case['user']);goal=decision['goal'] if decision['accepted'] else 'other'
        full,budget=prompt_for(state,case['user'],goal,tok)
        current,_=prompt_for(fresh_state(),case['user'],goal,tok)
        assert full==case['prompt']
        assert budget['retained_turns']==1 and budget['omitted_whole_turns']==0
        for mode in ('current_query_full_memory','current_query_split_memory'):
            start=time.monotonic()
            a,pa=encode(current if mode=='current_query_split_memory' else full,source.cores[0])
            b,pb=encode(full,source.cores[1]);memory=torch.cat([a,b],1);padding=torch.cat([pa,pb],1)
            ids=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(current).ids+[tok.token_to_id('[ASSISTANT]')]
            output=[];ended=False
            for _ in range(min(96,decoder.config['context']-len(ids))):
                token=int(decoder(torch.tensor([ids]),memory,padding)[0,-1].argmax())
                if token==tok.token_to_id('[EOS]'):ended=True;break
                ids.append(token);output.append(token)
            answer=tok.decode(output)
            item=dict(mode=mode,family=case['family'],history=case['history'],user=case['user'],answer=answer,
                expected=case['answer'],exact=answer==case['answer'],ended_with_eos=ended,
                full_history_present_in_encoder_memory=True,seconds=round(time.monotonic()-start,3))
            rows.append(item)
            (R/'replies.json').write_text(json.dumps(dict(rows=rows),ensure_ascii=False,indent=2),encoding='utf-8')
            print(json.dumps({k:item[k] for k in ('mode','user','answer','exact')},ensure_ascii=False),flush=True)
    conversation.guard.verify()
summary=dict(model_sha256=record['sha256'],optimizer_updates=0,weights_changed=False,
    previous_full_query_correct=sum(r['exact'] for r in baseline),total=8,
    current_query_full_memory_correct=sum(r['exact'] for r in rows if r['mode']=='current_query_full_memory'),
    current_query_split_memory_correct=sum(r['exact'] for r in rows if r['mode']=='current_query_split_memory'),
    scope='Diagnostic on previously observed context-independent instructions; not a new generalization benchmark',
    application_deployed=False)
(R/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
print(json.dumps(summary),flush=True)
