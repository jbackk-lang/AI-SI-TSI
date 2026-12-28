"""Observe the encoder memory at every decoding step; no weight modifications."""
from pathlib import Path
import hashlib,json,time,torch
from research_model_runtime import _restore_raw
W=Path(__file__).resolve().parent;R=W/'dialogue-evidence-20261024-v1';P=W/'language-foundation-20261024-v1/history-memory-2'
torch.set_num_threads(2);record=json.loads((P/'generator-result.json').read_text());runtime,guard=_restore_raw(torch.load(P/record['checkpoint'],weights_only=True,map_location='cpu'))
cases=json.loads((R/'data.json').read_text(encoding='utf-8'))['held_out'][:2]
rows=[]
for case in cases:
 steps=[]
 def observe(module,args):
  memory=args[1];mask=args[2]
  steps.append(dict(memory_shape=list(memory.shape),unmasked=int((~mask).sum()),
    memory_sha256=hashlib.sha256(memory.detach().cpu().contiguous().numpy().tobytes()).hexdigest(),
    mask_sha256=hashlib.sha256(mask.detach().cpu().contiguous().numpy().tobytes()).hexdigest(),
    finite=bool(torch.isfinite(memory).all()),norm=float(memory.norm())))
 handle=runtime.decoder.register_forward_pre_hook(observe)
 try:reply=runtime.answer(case['prompt'],decoder_text=case['decoder_prompt'],max_new_tokens=64)
 finally:handle.remove()
 tokens=runtime.encoders._tokenizer.encode(case['prompt']);start=case['prompt'].index(case['source']);end=start+len(case['source'])
 covered={i for a,b in tokens.offsets for i in range(max(a,start),min(b,end))}
 complete=all(i in covered for i in range(start,end) if not case['prompt'][i].isspace())
 item=dict(source=case['source'],question=case['question'],answer=reply['text'],expected=case['answer'],
  source_present_in_encoder=case['source'] in case['prompt'],source_present_in_decoder=case['source'] in case['decoder_prompt'],
  source_characters_tokenized=complete,encoder_tokens=len(tokens.ids)+3,decoder_limit=runtime.decoder.config['context'],
  generation_steps=len(steps),memory_unchanged_through_answer=len({s['memory_sha256'] for s in steps})==1,
  mask_unchanged_through_answer=len({s['mask_sha256'] for s in steps})==1,all_memory_steps_finite=all(s['finite'] for s in steps),
  first_step=steps[0],last_step=steps[-1],termination=reply['termination'])
 assert item['source_present_in_encoder'] and item['source_present_in_decoder'] and complete
 assert item['memory_unchanged_through_answer'] and item['mask_unchanged_through_answer'] and item['all_memory_steps_finite']
 assert item['first_step']['norm']>0 and not reply['truncated']
 rows.append(item);print(json.dumps(item,ensure_ascii=False),flush=True)
guard.verify();(R/'buffer-audit.json').write_text(json.dumps(dict(weights_changed=False,cases=rows),ensure_ascii=False,indent=2),encoding='utf-8')
