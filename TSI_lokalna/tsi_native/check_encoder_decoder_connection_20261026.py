"""Audit real full-TSI encoder -> memory -> decoder dependencies; no updates."""
import hashlib
import json
from pathlib import Path
import torch
from torch.nn import functional as F
from entry_memory_runtime import restore_entry_runtime
from source_role_groups import source_role_groups

W=Path(__file__).resolve().parent
torch.set_num_threads(1)
record=json.loads((W/'MODEL_FOR_SOURCE_TESTS.json').read_text(encoding='utf-8'))
path=W/record['checkpoint']
assert hashlib.sha256(path.read_bytes()).hexdigest()==record['sha256']
raw=torch.load(path,map_location='cpu',weights_only=True)
runtime,guard=restore_entry_runtime(raw)
source,decoder=runtime.encoders,runtime.decoder
for name,p in source.named_parameters():p.requires_grad_(name not in guard.reference)
for p in decoder.parameters():p.requires_grad_(True)
source.eval();decoder.eval();source.coupling_enabled=False
text='Ewa ma zielony plecak. Adam ma czerwony plecak.\nPytanie: Jakiego koloru jest plecak Ewy?'
st=source._tokenizer;tok=runtime.tokenizer;encoded=st.encode(text)
x=torch.tensor([[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+encoded.ids+[st.token_to_id('[ASSISTANT]')]])
prefix=torch.tensor([x.shape[1]]);groups=torch.tensor([source_role_groups(text,encoded)])
memory,padding=runtime.prepare_memory(x,prefix,groups,evidence_scope=True)
memory.retain_grad()
p=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(text).ids+[tok.token_to_id('[ASSISTANT]')]
gold=tok.encode('zielony').ids+[tok.token_to_id('[EOS]')]
ids=torch.tensor([p+gold[:-1]])
logits=decoder(ids,memory,padding)
loss=F.cross_entropy(logits[0,len(p)-1:],torch.tensor(gold));loss.backward()
def grads(prefix):
    selected=[p for n,p in source.named_parameters() if n.startswith(prefix)]
    return dict(tensors=len(selected),nonzero_gradients=sum(p.grad is not None and bool(p.grad.abs().sum()>0) for p in selected),gradient_l1=sum(float(p.grad.abs().sum()) for p in selected if p.grad is not None))
gradient_report={f'encoder_{i}':grads(f'cores.{i}.') for i in range(2)}
gradient_report.update({f'encoder_{i}_H512':grads(f'cores.{i}.retained.language.expansion_context.') for i in range(2)})
half=memory.shape[1]//2
with torch.no_grad():
    original=logits.detach()
    influence={}
    for i in range(2):
        changed=memory.detach().clone();changed[:,i*half:(i+1)*half]=0
        influence[f'encoder_{i}']=float((decoder(ids,changed,padding)-original).abs().max())
    changed=ids.clone();changed[0,-1]=(int(changed[0,-1])+1)%decoder.config['vocab']
    causal_difference=float((decoder(changed,memory.detach(),padding)[:,:-1]-original[:,:-1]).abs().max())
guard.verify()
result=dict(checkpoint=record['checkpoint'],gradients=gradient_report,encoder_ablation_max_logit_change=influence,
            decoder_causal_prefix_difference=causal_difference,frozen_logic_count=len(guard.reference),frozen_logic_unchanged=True,
            cross_attention_gates=decoder.cross_gate.detach().tanh().tolist(),optimizer_step_performed=False,production_changed=False)
(W/'encoder-decoder-connection-20261026.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
assert all(r['gradient_l1']>0 for r in gradient_report.values()),result
assert all(v>0 for v in influence.values()),result
assert causal_difference<1e-4,result
print(json.dumps(result),flush=True)
