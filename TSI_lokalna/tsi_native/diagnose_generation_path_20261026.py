"""Token-level diagnosis: parity, forced-prefix recovery, memory and full history."""
import hashlib,json,math,torch
from pathlib import Path
from torch.nn import functional as F
from entry_memory_runtime import restore_entry_runtime
from entry_joint_batch_20261026 import EntryJointBatch
from source_role_groups import source_role_groups
W=Path(__file__).resolve().parent;P=W/'joint-dialogue-training-20261026-language-v4';R=W/'generation-path-diagnosis-20261026-v1';R.mkdir(exist_ok=True)
assert not (R/'result.json').exists(),'Keep prior diagnosis'
torch.set_num_threads(2);raw=torch.load(P/'candidate.pt',map_location='cpu',weights_only=True);rt,guard=restore_entry_runtime(raw);rt.encoders.eval().requires_grad_(False);rt.decoder.eval().requires_grad_(False);batch=EntryJointBatch(rt)
data=json.loads((P/'data.json').read_text(encoding='utf-8'));chosen=[]
for topic in ('conversation_opening','topic_and_followup','dictionary_definition','dictionary_usage'):
 rows=[r for r in data['dev'] if r['topic']==topic];chosen+=rows[:2 if topic in ('conversation_opening','topic_and_followup') else 1]
chosen.append(data['protected'][0]);tok=rt.tokenizer;st=rt.encoders._tokenizer;bos,user,assistant,eos=[tok.token_to_id(v) for v in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
reports=[]
@torch.inference_mode()
def generate(prefix,memory,padding,forced=()):
 ids=list(prefix)+list(forced);out=list(forced);trace=[];ended=False
 for _ in range(64):
  if len(ids)>=rt.decoder.config['context']:break
  logits=rt.decoder(torch.tensor([ids]),memory,padding)[0,-1];prob=logits.softmax(-1);selected=int(logits.argmax());top=prob.topk(3)
  if len(trace)<12:trace.append(dict(token=selected,piece=tok.id_to_token(selected),probability=float(prob[selected]),top3=[dict(piece=tok.id_to_token(int(i)),p=float(p)) for p,i in zip(top.values,top.indices)]))
  if selected==eos:ended=True;break
  ids.append(selected);out.append(selected)
 return dict(text=tok.decode(out),with_special_tokens=tok.decode(out,skip_special_tokens=False),pieces=[tok.id_to_token(i) for i in out],ids=out,ended_with_eos=ended,trace=trace)
with torch.inference_mode():
 for i,row in enumerate(chosen):
  source_ids,groups,prefix,gold=batch.encoded(row);x=torch.tensor([source_ids]);p=torch.tensor([len(source_ids)]);g=torch.tensor([groups]);memory,pad=rt.prepare_memory(x,p,g,evidence_scope=row.get('evidence_scope',False));ids=torch.tensor([prefix+gold[:-1]])
  direct=rt.decoder(ids,memory,pad)[0,len(prefix)-1:];training,truth=batch.forward([row])[0];difference=float((direct-training).abs().max());assert difference<2e-4
  predictions=direct.argmax(-1);errors=torch.where(predictions!=truth)[0].tolist();accuracy=float((predictions==truth).float().mean());plain=generate(prefix,memory,pad)
  word=min(len(gold)-1,len(tok.encode(row['answer'].split()[0]).ids));middle=min(len(gold)-1,max(word,len(gold)//2));recoveries=[]
  for count in sorted({word,middle}):recoveries.append(dict(forced_tokens=count,forced_text=tok.decode(gold[:count]),output=generate(prefix,memory,pad,gold[:count])))
  zero=torch.zeros_like(memory);without=rt.decoder(ids,zero,pad)[0,len(prefix)-1:]
  memory_effect=dict(first_token_max_logit_change=float((direct[0]-without[0]).abs().max()),first_token_kl=float(F.kl_div(without[0].log_softmax(-1),direct[0].softmax(-1),reduction='sum')),teacher_forced_nll_with_memory=float(F.cross_entropy(direct,truth)),teacher_forced_nll_zero_memory=float(F.cross_entropy(without,truth)),zero_memory_greedy=generate(prefix,zero,pad)['text'])
  full_prefix=[bos,user]+tok.encode(row['prompt']).ids+[assistant];full=None
  if row['prompt']!=row['decoder_prompt'] and len(full_prefix)+len(gold)<=rt.decoder.config['context']:
   full_logits=rt.decoder(torch.tensor([full_prefix+gold[:-1]]),memory,pad)[0,len(full_prefix)-1:]
   full=dict(nll=float(F.cross_entropy(full_logits,truth)),token_accuracy=float((full_logits.argmax(-1)==truth).float().mean()),output=generate(full_prefix,memory,pad))
  result=dict(index=i,topic=row.get('topic','protected'),question=row.get('user',row.get('question',row['prompt'])),expected=row['answer'],train_inference_max_logit_difference=difference,teacher_forced_token_accuracy=accuracy,first_teacher_forced_error=errors[0] if errors else None,expected_pieces=[tok.id_to_token(t) for t in gold],teacher_predicted_pieces=[tok.id_to_token(int(t)) for t in predictions],greedy=plain,provided_prefix_recovery=recoveries,memory_effect=memory_effect,full_history_decoder=full)
  reports.append(result);(R/'cases.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(dict(index=i,topic=result['topic'],expected=row['answer'],greedy=plain['text'],teacher_token_accuracy=accuracy,first_error=result['first_teacher_forced_error'],prefix_outputs=[r['output']['text'] for r in recoveries],zero_memory=memory_effect['zero_memory_greedy'],full_history=full['output']['text'] if full else None),ensure_ascii=False),flush=True)
assert guard.verify()
parent=torch.load(W/'source-bridge-training-20261026-v1/candidate.pt',map_location='cpu',weights_only=True)
summary=dict(checkpoint_sha256=hashlib.sha256((P/'candidate.pt').read_bytes()).hexdigest(),cases=len(reports),max_train_inference_difference=max(r['train_inference_max_logit_difference'] for r in reports),greedy_correct=sum(r['greedy']['text']==r['expected'] for r in reports),teacher_all_tokens_correct=sum(r['teacher_forced_token_accuracy']==1 for r in reports),median_teacher_token_accuracy=float(torch.tensor([r['teacher_forced_token_accuracy'] for r in reports]).median()),same_output_without_memory=sum(r['greedy']['text']==r['memory_effect']['zero_memory_greedy'] for r in reports),cross_gates_parent=parent['generator_weights']['cross_gate'].tolist(),cross_gates_current=rt.decoder.cross_gate.tolist(),last_training_gate_learning_rate=2e-6,weights_changed=False,production_changed=False)
(R/'result.json').write_text(json.dumps(summary,indent=2),encoding='utf-8');print(json.dumps(summary),flush=True)
