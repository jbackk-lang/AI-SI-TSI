"""Inspect retrieval and unconstrained token generation without updating weights."""
import json, hashlib, torch
from pathlib import Path
from entry_memory_runtime import restore_entry_runtime, entry_layout, lexical_vectors
from source_role_groups import source_role_groups

W=Path(__file__).resolve().parent
R=W/'source-output-diagnosis-20261026-v1';R.mkdir(exist_ok=True)
torch.set_num_threads(2)
P=W/'crossed-source-training-20261025-completed-v1'
raw=torch.load(P/'candidate.pt',map_location='cpu',weights_only=True)
runtime,guard=restore_entry_runtime(raw)
runtime.encoders.eval();runtime.decoder.eval()
data=json.loads((P/'data.json').read_text(encoding='utf-8'))
answers=json.loads((P/'held-after.json').read_text(encoding='utf-8'))
# Diagnostic examples remain evaluation-only and are never added to training.
indices=[0,1,4,40,41,56,96,104]
tok=runtime.tokenizer;st=runtime.encoders._tokenizer
report=[]
with torch.inference_mode():
 for index in indices:
  row=data['held'][index];enc=st.encode(row['prompt'])
  ids=[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+enc.ids+[st.token_to_id('[ASSISTANT]')]
  x=torch.tensor([ids]);p=torch.tensor([len(ids)]);g=torch.tensor([source_role_groups(row['prompt'],enc)])
  q,entries=entry_layout(runtime.encoders,x[0],p[0]);addresses=[]
  for entry in entries:
   qv,kv=lexical_vectors(runtime.encoders,q,entry['key'])
   probability=float(runtime.decoder.entry_address(qv,kv).sigmoid())
   addresses.append(dict(key=entry['key'],value=entry['value'],probability=probability))
  memory,padding=runtime.prepare_memory(x,p,g,evidence_scope=True)
  prefix=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(row['decoder_prompt']).ids+[tok.token_to_id('[ASSISTANT]')]
  gold=tok.encode(row['answer']).ids+[tok.token_to_id('[EOS]')]
  z=runtime.decoder(torch.tensor([prefix+gold[:-1]]),memory,padding)[0,len(prefix)-1:]
  predicted=z.argmax(-1).tolist();first_error=next((i for i,(a,b) in enumerate(zip(predicted,gold)) if a!=b),None)
  top=z[0].softmax(-1).topk(5)
  output=dict(index=index,question=row['question'],sources=row['sources'],expected=row['answer'],greedy_answer=answers[index]['answer'],addressing=addresses,teacher_forced_exact=predicted==gold,first_teacher_forced_error=first_error,expected_pieces=[tok.id_to_token(t) for t in gold],predicted_pieces=[tok.id_to_token(t) for t in predicted],first_token_top5=[dict(piece=tok.id_to_token(int(i)),p=float(v)) for v,i in zip(top.values,top.indices)])
  report.append(output);print(json.dumps(output,ensure_ascii=False),flush=True)
 assert guard.verify()
result=dict(checkpoint_sha256=hashlib.sha256((P/'candidate.pt').read_bytes()).hexdigest(),weights_updated=False,decoder_cross_gates=runtime.decoder.cross_gate.detach().tolist(),examples=report)
(R/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
