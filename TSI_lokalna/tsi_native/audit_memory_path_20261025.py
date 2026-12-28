"""Inspect the actual answer loss path without changing any checkpoint."""
from pathlib import Path
import json,torch
from torch.nn import functional as F
from ternary_readout_decoder import restore_readout
from source_role_groups import source_role_groups
W=Path(__file__).resolve().parent
torch.set_num_threads(2)
raw=torch.load(W/'meaning-recovery-20261025-v1/candidate.pt',map_location='cpu',weights_only=True)
runtime,_=restore_readout(raw)
source=runtime.encoders.eval().requires_grad_(True);source.joint_gradients=True
source.coupling_enabled=False;decoder=runtime.decoder.eval().requires_grad_(True)
tok=runtime.tokenizer;st=source._tokenizer
rows=json.loads((W/'meaning-generalization-20261025-v2/data.json').read_text(encoding='utf-8'))['train']
row=rows[0];encoded=st.encode(row['prompt'])
x=torch.tensor([[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+encoded.ids+[st.token_to_id('[ASSISTANT]')]])
p=torch.tensor([x.shape[1]]);groups=torch.tensor([source_role_groups(row['prompt'],encoded)])
prefix=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(row['decoder_prompt']).ids+[tok.token_to_id('[ASSISTANT]')]
gold=tok.encode(row['answer']).ids+[tok.token_to_id('[EOS]')]
ids=torch.tensor([prefix+gold[:-1]])
memory=torch.cat([c.represent(x,p,groups)[1] for c in source.cores],1)
mask=torch.zeros_like(x,dtype=torch.bool);mask[:,:2]=True;mask[:,-1]=True;padding=torch.cat([mask,mask],1)
F.cross_entropy(decoder(ids,memory,padding)[0,len(prefix)-1:],torch.tensor(gold)).backward()
names=['cores.0.','cores.1.','question_reader.','definition_reader.','definition_role.','definition_copy_gate.','definition_readout.','source_feedback.']
report={}
for name in names:
 params=[(n,v) for n,v in source.named_parameters() if n.startswith(name)]
 report[name]=dict(tensors=len(params),gradient_tensors=sum(v.grad is not None for _,v in params),nonzero_gradient_tensors=sum(v.grad is not None and bool(v.grad.ne(0).any()) for _,v in params),gradient_norm=sum(float(v.grad.norm()) for _,v in params if v.grad is not None))
result=dict(groups=report,cross_attention_gates=decoder.cross_gate.detach().tolist(),unknown_tokens={head:st.encode(head).tokens for head in ('rovek','fim','piv','zamek')},production_changed=False)
(W/'memory-path-audit-20261025.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
