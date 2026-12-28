"""Learn memory-to-decoder attention with full-vocabulary onset loss and replay."""
import copy,hashlib,json,random,time,torch
from pathlib import Path
from torch.nn import functional as F
from entry_memory_runtime import restore_entry_runtime,entry_token_weights,entry_evidence_features
from source_role_groups import source_role_groups

W=Path(__file__).resolve().parent;P=W/'crossed-source-training-20261025-completed-v1'
R=W/'source-bridge-training-20261026-v1';R.mkdir(exist_ok=True)
assert not (R/'protocol.json').exists(),'Preserve prior training'
torch.set_num_threads(2);torch.manual_seed(261026);rng=random.Random(261026)
raw=torch.load(P/'candidate.pt',map_location='cpu',weights_only=True)
parent_hash=hashlib.sha256((P/'candidate.pt').read_bytes()).hexdigest()
assert parent_hash==json.loads((P/'result.json').read_text())['sha256']
runtime,guard=restore_entry_runtime(raw);source=runtime.encoders.eval().requires_grad_(False)
decoder=runtime.decoder.eval().requires_grad_(False);source.coupling_enabled=False
trainable_names=[]
for name,param in decoder.named_parameters():
 if name.startswith(('cross_attention.','cross_norm.','entry_evidence_projection.')) or name=='cross_gate':
  param.requires_grad_(True);trainable_names.append(name)
teacher=copy.deepcopy(decoder).eval().requires_grad_(False)
data=json.loads((P/'data.json').read_text(encoding='utf-8'))
train=data['train'];dev=data['dev'];protected=data['protected'];historical=data['replay']
tok=runtime.tokenizer;st=source._tokenizer
bos,user,assistant,eos=[tok.token_to_id(v) for v in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
cache={};teacher_cache={}
protocol=dict(parent_sha256=parent_hash,trainable_names=trainable_names,trainable_parameters=sum(p.numel() for p in decoder.parameters() if p.requires_grad),loss='Full vocabulary first-token margin + onset CE + sequence CE; historical teacher KL',train_n=len(train),dev_n=len(dev),training_steps_planned=60,held_used_for_training_or_selection=False,encoders_and_lexical_address_frozen=True,compiled_rules_frozen=True,production_changed=False)
(R/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8')
print(json.dumps(dict(phase='prepared',**protocol)),flush=True)

def key(row):return row['prompt'],row['decoder_prompt'],row['answer'],row.get('evidence_scope',False),row.get('word'),row.get('withheld',False)
def inputs(row):
 k=key(row)
 if k not in cache:
  with torch.inference_mode(False),torch.no_grad():
   enc=st.encode(row['prompt']);ids=[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+enc.ids+[st.token_to_id('[ASSISTANT]')]
   x=torch.tensor([ids]);prefix=torch.tensor([len(ids)]);g=torch.tensor([source_role_groups(row['prompt'],enc)])
   memory=torch.cat([c.represent(x,prefix,g)[1] for c in source.cores],1)
   route=entry_token_weights(source,decoder.entry_address,x,prefix);route=torch.cat((route,route),1).unsqueeze(-1)
   memory=memory+decoder.entry_memory_projection(memory)*route
   summary,coverage=entry_evidence_features(source,decoder.entry_address,x,prefix,include_scope=True,include_absence=True,evidence_scope=row.get('evidence_scope',False))
   valid=torch.ones(1,len(ids),dtype=torch.bool);valid[:,:2]=False;valid[:,-1]=False;padding=~torch.cat((valid,valid),1)
   if row.get('word') is not None and not row.get('withheld'):memory=decoder.condition_memory(memory,row['word'],g,padding)
   prefix_ids=[bos,user]+tok.encode(row['decoder_prompt']).ids+[assistant];gold=tok.encode(row['answer']).ids+[eos]
   cache[k]=(memory.detach(),summary.detach(),torch.cat((coverage,coverage),1).unsqueeze(-1).detach(),padding,torch.tensor([prefix_ids+gold[:-1]]),torch.tensor(gold),len(prefix_ids)-1)
 return cache[k]
def logits(row,reference=False):
 memory,summary,coverage,padding,ids,gold,start=inputs(row);model=teacher if reference else decoder
 memory=memory+model.entry_evidence_projection(summary)[:,None,:]*coverage
 return model(ids,memory,padding,memory_word=row.get('word'))[0,start:],gold
@torch.no_grad()
def evaluate(rows):
 hits=[];loss=[]
 for row in rows:
  z,g=logits(row);hits.append(bool(torch.equal(z.argmax(-1),g)));loss.append(float(F.cross_entropy(z,g)))
 return dict(correct=sum(hits),total=len(rows),hits=hits,loss=sum(loss)/len(loss))
def source_loss(row):
 z,g=logits(row);other=z[0].clone();other[g[0]]=-torch.inf
 return F.cross_entropy(z,g)+3*F.cross_entropy(z[:1],g[:1])+.5*F.softplus(1+other.max()-z[0,g[0]])
def rehearsal_loss(row):
 k=key(row)
 if k not in teacher_cache:
  with torch.no_grad():teacher_cache[k]=logits(row,True)[0].softmax(-1).detach()
 z,g=logits(row)
 return F.cross_entropy(z,g)+F.kl_div(z.log_softmax(-1),teacher_cache[k],reduction='batchmean')
baseline_old=evaluate(protected);baseline_hist=evaluate(historical);baseline_dev=evaluate(dev)
assert baseline_old['correct']==82 and baseline_hist['correct']==66
replay=[r for r,hit in zip(protected,baseline_old['hits']) if hit]+historical
assert len(replay)==148
print(json.dumps(dict(phase='baseline',old=baseline_old['correct'],historical=baseline_hist['correct'],dev=baseline_dev['correct'])),flush=True)
snapshot=lambda:{name:value.detach().clone() for name,value in decoder.state_dict().items() if name in trainable_names}
best=snapshot();selected=0;best_key=(baseline_dev['correct'],-baseline_dev['loss']);history=[]
groups={answer:[r for r in train if r['answer']==answer] for answer in ('Budowla.','Mechanizm.','Doprecyzuj znaczenie.')}
for rows in groups.values():rng.shuffle(rows)
rng.shuffle(replay)
optimizer=torch.optim.AdamW([{'params':[p for n,p in decoder.named_parameters() if p.requires_grad and n.startswith('entry_evidence_projection.')],'lr':1e-4},{'params':[p for n,p in decoder.named_parameters() if p.requires_grad and not n.startswith('entry_evidence_projection.')],'lr':1e-5}],weight_decay=0)
start=time.monotonic();steps=0
for step in range(1,61):
 optimizer.zero_grad(set_to_none=True);loss_value=0.
 for rows in groups.values():
  loss=source_loss(rows[(step-1)%len(rows)])/3;loss_value+=float(loss.detach());loss.backward()
 for offset in range(2):
  loss=rehearsal_loss(replay[(2*(step-1)+offset)%len(replay)])*.75;loss_value+=float(loss.detach());loss.backward()
 torch.nn.utils.clip_grad_norm_([p for p in decoder.parameters() if p.requires_grad],1.,error_if_nonfinite=True)
 optimizer.step();guard.verify();steps=step
 if step%5==0:print(json.dumps(dict(phase='learning',step=step,loss=loss_value,seconds=round(time.monotonic()-start,1))),flush=True)
 if step%20:continue
 old=evaluate(protected);hist=evaluate(historical);development=evaluate(dev)
 safe=all(not a or b for a,b in zip(baseline_old['hits'],old['hits'])) and hist['correct']==66
 record=dict(step=step,old=old['correct'],historical=hist['correct'],development=development['correct'],old_correct_preserved=safe,loss=development['loss']);history.append(record)
 (R/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8');print(json.dumps(record),flush=True)
 if safe and (development['correct'],-development['loss'])>best_key:
  best=snapshot();best_key=(development['correct'],-development['loss']);selected=step
torch.save(dict(weights=snapshot(),optimizer=optimizer.state_dict(),step=steps),R/'last-unselected-training-state.pt')
decoder.load_state_dict(best,strict=False)
for name,value in source.state_dict().items():assert torch.equal(value,raw['encoder_checkpoint']['weights'][name]),name
for name,value in decoder.state_dict().items():
 if name not in trainable_names:assert torch.equal(value,raw['generator_weights'][name]),name
assert guard.verify()
checkpoint={**raw,'generator_weights':{k:v.detach().clone() for k,v in decoder.state_dict().items()},'parent_checkpoint_sha256':parent_hash,'training_curriculum':'memory_decoder_bridge_full_vocab_onset','selected_training_step':selected}
torch.save(checkpoint,R/'candidate.pt')

@torch.no_grad()
def generate(rows,label):
 output=[]
 for i,row in enumerate(rows):
  memory,summary,coverage,padding,ids,gold,onset=inputs(row);memory=memory+decoder.entry_evidence_projection(summary)[:,None,:]*coverage
  prefix=ids[0,:onset+1].tolist();generated=[]
  for _ in range(32):
   v=int(decoder(torch.tensor([prefix+generated]),memory,padding,memory_word=row.get('word'))[0,-1].argmax())
   if v==eos:break
   generated.append(v)
  answer=tok.decode(generated)
  output.append(dict(question=row['question'],sources=row['sources'],expected=row['answer'],answer=answer,correct=answer==row['answer'],ended_with_eos=v==eos))
  if (i+1)%14==0:print(json.dumps(dict(phase=label,done=i+1,total=len(rows))),flush=True)
 (R/(label+'.json')).write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf-8')
 return output
held=generate(data['held'],'held-after');novel=generate(data['novel'],'novel-after')
def score(rows):
 return dict(correct=sum(r['correct'] for r in rows),total=len(rows),unexpected_response_forms=sum(r['answer'] not in ('Budowla.','Mechanizm.','Doprecyzuj znaczenie.') for r in rows),unsafe_definite_on_unknown=sum(r['expected']=='Doprecyzuj znaczenie.' and r['answer'] in ('Budowla.','Mechanizm.') for r in rows))
old=evaluate(protected);hist=evaluate(historical);dv=evaluate(dev)
assert all(not a or b for a,b in zip(baseline_old['hits'],old['hits'])) and hist['correct']==66
result=dict(selected_step=selected,steps=steps,trainable_parameters=protocol['trainable_parameters'],old_before=baseline_old['correct'],old_after=old['correct'],old_total=len(protected),historical_correct=hist['correct'],historical_total=66,development_before=baseline_dev['correct'],development_after=dv['correct'],development_total=len(dev),held_after=score(held),novel_after=score(novel),all_original_encoders_reader_and_nontrainable_weights_unchanged=True,frozen_rules_unchanged=True,production_changed=False,checkpoint='candidate.pt',sha256=hashlib.sha256((R/'candidate.pt').read_bytes()).hexdigest())
(R/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
