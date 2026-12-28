from pathlib import Path
import json,torch
from ternary_memory_decoder import restore_ternary
from source_role_groups import source_role_groups
W=Path(__file__).resolve().parent;R=W/'ternary-memory-training-20261024'
torch.set_num_threads(1);record=json.loads((R/'result.json').read_text());runtime,guard=restore_ternary(torch.load(R/record['checkpoint'],weights_only=True,map_location='cpu'))
cases=json.loads((R/'data.json').read_text(encoding='utf-8'))['held_out'][:3];st=runtime.encoders._tokenizer;tok=runtime.tokenizer
row=cases[0];encoded=st.encode(row['prompt']);ids=[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+encoded.ids+[st.token_to_id('[ASSISTANT]')]
x=torch.tensor([ids]);prefix=torch.tensor([len(ids)]);groups=torch.tensor([source_role_groups(row['prompt'],encoded)])
mask=torch.zeros(1,len(ids),dtype=torch.bool);mask[:,:2]=True;mask[:,-1]=True;padding=torch.cat([mask,mask],1)
query=torch.tensor([[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(row['decoder_prompt']).ids+[tok.token_to_id('[ASSISTANT]')]])
rows=[]
with torch.no_grad():
 memory=torch.cat([c.represent(x,prefix,groups)[1] for c in runtime.encoders.cores],1)
 baseline=runtime.decoder(query,memory,padding)[0,-1]
 for row in cases:
  conditioned=runtime.decoder.condition_memory(memory,row['memory_word'],groups,padding);logits=runtime.decoder(query,conditioned,padding)[0,-1]
  target=tok.encode(row['answer']).ids[0];top=int(logits.argmax())
  rows.append(dict(status=row['status'],projection_norm=float(runtime.decoder.truth_projection.weight.norm()),memory_change_norm=float((conditioned-memory).norm()),
   max_logit_change=float((logits-baseline).abs().max()),correct_first_token=tok.id_to_token(target),predicted_first_token=tok.id_to_token(top),
   correct_first_probability=float(logits.softmax(-1)[target]),correct_first_margin=float(logits[target]-logits.max())))
(R/'signal-strength.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(rows,ensure_ascii=False,indent=2))
