"""Make newly learned exercises part of subsequent protected rehearsal."""
import argparse,json,torch
from unified_conversation_runtime import W,load_variant
from source_role_groups import source_role_groups
torch.set_num_threads(1)
parser=argparse.ArgumentParser();parser.add_argument('--run-dir',choices=['run-2','context-1','context-full-1','joint-context-1','joint-context-2','current-turn-alignment-1','turn-role-alignment-1','turn-role-alignment-2','current-query-memory-1','history-memory-2'],default='run-2');args=parser.parse_args()
R=W/'language-foundation-20261024-v1'/args.run_dir
runtime,record=load_variant(run='language-foundation-20261024-v1/'+args.run_dir)
raw=runtime.runtime;tok=raw.tokenizer;st=raw.encoders._tokenizer
old=json.loads((W/'consolidation-20261024-v1/protected-8.json').read_text(encoding='utf-8'))[:48]
core=[r for r in json.loads((R.parent/'dataset.json').read_text(encoding='utf-8'))['train'] if r['stage']==0]
rows=old+core;proof=[]
with torch.inference_mode():
    for row in rows:
        prompt=row['prompt'];enc=st.encode(prompt)
        src=[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+enc.ids+[st.token_to_id('[ASSISTANT]')]
        x=torch.tensor([src]);p=torch.tensor([len(src)]);groups=torch.tensor([source_role_groups(prompt,enc)])
        memory=torch.cat([c.represent(x,p,groups)[1] for c in raw.encoders.cores],1)
        mask=torch.zeros(1,len(src),dtype=torch.bool);mask[:,:2]=True;mask[:,-1]=True;pad=torch.cat([mask,mask],1)
        prefix=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(prompt).ids+[tok.token_to_id('[ASSISTANT]')]
        target=tok.encode(row['answer']).ids+[tok.token_to_id('[EOS]')]
        z=raw.decoder(torch.tensor([prefix+target[:-1]]),memory,pad)[0,len(prefix)-1:]
        ok=z.argmax(-1).tolist()==target
        proof.append(dict(prompt=prompt,causal_greedy_exact=ok));assert ok,prompt
result=dict(model_sha256=record['sha256'],old_examples=48,newly_mastered_examples=8,total=56,
    examples=rows,proof=proof,scope='Exact previously learned answers, not a general language benchmark')
(R/'protected56.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(protected_correct=56,protected_total=56,new_examples_added=8)),flush=True)
