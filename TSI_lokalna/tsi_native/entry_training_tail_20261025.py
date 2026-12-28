# Appended by prepare_entry_training_20261025.py to the explicit frozen setup.
address=decoder.entry_address;address.requires_grad_(True)
projection=decoder.entry_memory_projection
assert not any(p.requires_grad for p in source.parameters())

def address_examples(rows):
 result=[]
 with torch.no_grad():
  for row in rows:
   x,p,*_=tensors(row);question,entries=entry_layout(source,x[0],p[0])
   for entry in entries:
    q,k=lexical_vectors(source,question,entry['key'])
    result.append((q.detach(),k.detach(),float(entry['key'].casefold()==row['entity'].casefold())))
 return result

address_train=address_examples(train);address_dev=address_examples(dev)
@torch.no_grad()
def address_metrics(examples):
 values=[(address(q,k),label) for q,k,label in examples]
 return dict(correct=sum(int(float(z)>0)==int(label) for z,label in values),total=len(values),loss=float(torch.stack([F.binary_cross_entropy_with_logits(z,z.new_tensor(label)) for z,label in values]).mean()))

optimizer=torch.optim.AdamW(address.parameters(),lr=1e-3,weight_decay=0)
initial_address=address_metrics(address_dev);best_address=initial_address;safe_address=copy.deepcopy(address.state_dict());address_step=0
for step in range(1,161):
 optimizer.zero_grad(set_to_none=True);indices=rng.sample(range(len(address_train)),min(16,len(address_train)))
 loss=torch.stack([F.binary_cross_entropy_with_logits(address(address_train[i][0],address_train[i][1]),address_train[i][1].new_tensor(address_train[i][2])) for i in indices]).mean()
 loss.backward();torch.nn.utils.clip_grad_norm_(address.parameters(),1.);optimizer.step()
 if step%40:continue
 metrics=address_metrics(address_dev)
 print(json.dumps(dict(phase='address_learning',step=step,development=metrics)),flush=True)
 if (metrics['correct'],-metrics['loss'])>(best_address['correct'],-best_address['loss']):
  best_address=metrics;safe_address=copy.deepcopy(address.state_dict());address_step=step
address.load_state_dict(safe_address);address.requires_grad_(False)
address_held=address_metrics(address_examples(held))
(R/'address-result.json').write_text(json.dumps(dict(initial_development=initial_address,development=best_address,held=address_held,selected_step=address_step,answers_generated=False),indent=2),encoding='utf-8')
projection.requires_grad_(True)
frozen_cache={};parent_probabilities={}
def frozen_inputs(row):
 x,p,groups,pad,ids,gold,start,weights=tensors(row)
 if row['prompt'] not in frozen_cache:
  with torch.inference_mode(False),torch.no_grad():
   first=source.cores[0].represent(x,p,groups)[1];second=source.cores[1].represent(x,p,groups)[1]
   routing=entry_token_weights(source,address,x,p)
   frozen_cache[row['prompt']]=(torch.cat((first,second),1).detach(),torch.cat((routing,routing),1).unsqueeze(-1).detach())
 return groups,pad,ids,gold,start,frozen_cache[row['prompt']]
def logits(row,parent_only=False):
 groups,pad,ids,gold,start,(memory,routing)=frozen_inputs(row)
 if not parent_only:memory=memory+projection(memory)*routing
 word=row.get('word')
 if word is not None and not row.get('withheld'):memory=decoder.condition_memory(memory,word,groups,pad)
 return decoder(ids,memory,pad,memory_word=word)[0,start:],gold
@torch.inference_mode()
def exact(rows):
 return [bool(torch.equal(z.argmax(-1),gold)) for row in rows for z,gold in [logits(row)]]
def known():return all(exact(original_new)) and all(exact(prior_pairs))
def nll(row):
 z,g=logits(row);return F.cross_entropy(z,g)
def distillation(row):
 key=json.dumps(row,sort_keys=True,ensure_ascii=False)
 if key not in parent_probabilities:
  with torch.no_grad():parent_probabilities[key]=logits(row,parent_only=True)[0].softmax(-1).detach()
 z,_=logits(row);return F.kl_div(z.log_softmax(-1),parent_probabilities[key],reduction='batchmean')

for row in (train[0],train[3],protected[71]):
 with torch.no_grad():
  x,p,g,pad,ids,gold,start,_=tensors(row);memory,padding=runtime.prepare_memory(x,p,g)
  assert torch.equal(pad,padding)
  word=row.get('word')
  if word is not None and not row.get('withheld'):memory=decoder.condition_memory(memory,word,g,pad)
  torch.testing.assert_close(decoder(ids,memory,pad,memory_word=word)[0,start:],logits(row)[0],rtol=0,atol=0)
initial_hits=exact(protected);initial_dev=sum(exact(dev));assert known()
assert all(not frozen_inputs(row)[-1][1].ne(0).any() for row in protected),'Old tasks overlap the new path; update rehearsal before training'
print(json.dumps(dict(phase='generator_baseline',old=sum(initial_hits),old_total=len(protected),dev=initial_dev,dev_total=len(dev),address_held=address_held,old_tasks_outside_new_path=True)),flush=True)
optimizer=torch.optim.AdamW(projection.parameters(),lr=3e-4,weight_decay=0)
safe=copy.deepcopy(projection.state_dict());selected=0;best_dev=initial_dev;steps=0;history=[];started=time.monotonic();order=list(range(len(pairs)));rng.shuffle(order)
for step in range(1,33):
 if time.monotonic()-started>420:break
 optimizer.zero_grad(set_to_none=True);a,b=pairs[order[(step-1)%len(order)]];total=0.
 for row,weight in ((a,.25),(b,.25),(unclear[(step-1)%len(unclear)],.25)):
  loss=weight*nll(row);total+=float(loss.detach());loss.backward()
 loss=.25*distillation(recent[(step-1)%len(recent)]);total+=float(loss.detach());loss.backward()
 torch.nn.utils.clip_grad_norm_(projection.parameters(),1.,error_if_nonfinite=True);optimizer.step();steps=step;guard.verify()
 if step%8:continue
 development=sum(exact(dev));retained=known();record=dict(step=step,dev=development,dev_total=len(dev),known_meanings_retained=retained,loss=total,seconds=round(time.monotonic()-started,1));history.append(record)
 (R/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8');print(json.dumps(record),flush=True)
 if retained and development>best_dev:safe=copy.deepcopy(projection.state_dict());best_dev=development;selected=step
# Keep the last research projection too, even when it is not selected.
torch.save(dict(projection=projection.state_dict(),address=address.state_dict(),step=steps,production_enabled=False),R/'last-unselected-research-state.pt')
projection.load_state_dict(safe)
for name,value in source.state_dict().items():assert torch.equal(value.cpu(),base['encoder_checkpoint']['weights'][name]),name
for name,value in base['generator_weights'].items():assert torch.equal(value,decoder.state_dict()[name].cpu()),name
answers=[]
for i,row in enumerate(held):
 answer=runtime.answer(row['prompt'],decoder_text=row['decoder_prompt'],max_new_tokens=32)['text']
 answers.append(dict(question=row['question'],sources=row['sources'],expected=row['answer'],answer=answer,exact=answer==row['answer']))
 (R/'held-answers.json').write_text(json.dumps(answers,ensure_ascii=False,indent=2),encoding='utf-8')
 if (i+1)%7==0:print(json.dumps(dict(phase='held_generation',done=i+1,total=len(held))),flush=True)
hits=exact(protected);retained=known();assert all(not old or new for old,new in zip(initial_hits,hits))
cp={**base,'format':'tsi_entry_memory_readout_v1','generator_weights':{k:v.detach().cpu().clone() for k,v in decoder.state_dict().items()},'parent_checkpoint_sha256':parent['sha256']};path=R/'candidate.pt';torch.save(cp,path)
result=dict(parent_sha256=parent['sha256'],steps=steps,selected_step=selected,address_development=best_address,address_held=address_held,old_before=sum(initial_hits),old_after=sum(hits),old_total=len(protected),baseline_correct_preserved=True,dev_before=initial_dev,dev_after=sum(exact(dev)),dev_total=len(dev),held_after=sum(r['exact'] for r in answers),held_total=len(held),held_complete_pairs=sum(answers[offset+2*i]['exact'] and answers[offset+2*i+1]['exact'] for offset in (0,14) for i in range(5)),known_meanings_retained=retained,old_encoder_and_decoder_weights_unchanged=True,frozen_rules_unchanged=guard.verify(),checkpoint='candidate.pt',sha256=hashlib.sha256(path.read_bytes()).hexdigest(),production_changed=False)
(R/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
