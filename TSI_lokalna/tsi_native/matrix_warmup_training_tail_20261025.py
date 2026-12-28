# Appended to the explicit setup by prepare_matrix_warmup_20261025.py.
projection=decoder.matrix_memory_projection
params=list(projection.parameters())
assert sum(p.numel() for p in params)==1344
assert [n for n,p in decoder.named_parameters() if p.requires_grad]==['matrix_memory_projection.weight']
assert not any(p.requires_grad for p in source.parameters())
optimizer=torch.optim.AdamW(params,lr=2e-3,weight_decay=0)
parent_probabilities={}

def distillation(row):
 key=json.dumps(row,sort_keys=True,ensure_ascii=False)
 if key not in parent_probabilities:
  with torch.no_grad():parent_probabilities[key]=logits(row,parent_only=True)[0].softmax(-1).detach()
 z,_,_=logits(row)
 return F.kl_div(z.log_softmax(-1),parent_probabilities[key],reduction='batchmean')

def new_loss(row):
 z,gold,_=logits(row)
 return F.cross_entropy(z,gold)

def known():return all(exact(original_new)) and all(exact(prior_pairs))

def generate(rows,label):
 output=[]
 for i,row in enumerate(rows):
  extra={};word=row.get('word')
  if word is not None:extra['readout_word' if row.get('withheld') else 'memory_word']=word
  answer=runtime.answer(row['prompt'],decoder_text=row['decoder_prompt'],max_new_tokens=32,**extra)['text']
  output.append(dict(question=row.get('question'),sources=row.get('sources'),case_type=row.get('case_type'),expected=row['answer'],answer=answer,exact=answer==row['answer']))
  (R/(label+'.json')).write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf-8')
  if (i+1)%7==0:print(json.dumps(dict(phase=label,done=i+1,total=len(rows))),flush=True)
 return output

# Check cached training memory against the actual inference implementation.
for row in [train[0],train[3],protected[71]]:
 with torch.no_grad():
  x,p,g,pad,ids,gold,start,_=tensors(row)
  memory,padding=runtime.prepare_memory(x,p,g)
  assert torch.equal(pad,padding)
  word=row.get('word')
  if word is not None and not row.get('withheld'):memory=decoder.condition_memory(memory,word,g,pad)
  z=decoder(ids,memory,pad,memory_word=word)[0,start:]
  torch.testing.assert_close(z,logits(row)[0],rtol=0,atol=0)
initial_hits=exact(protected);initial_old=sum(initial_hits);initial_dev=sum(exact(dev));assert known()
print(json.dumps(dict(phase='baseline',old=initial_old,old_total=len(protected),dev=initial_dev,dev_total=len(dev),cached_path_exact=True,trainable_parameters=1344)),flush=True)
pair_order=list(range(len(pairs)));rng.shuffle(pair_order)
safe=copy.deepcopy(projection.state_dict());best_dev=initial_dev;selected=0;steps=0;history=[];started=time.monotonic()
for step in range(1,97):
 if time.monotonic()-started>480:break
 optimizer.zero_grad(set_to_none=True);a,b=pairs[pair_order[(step-1)%len(pairs)]];total=0.
 for row,weight in ((a,.15),(b,.15),(unclear[(step-1)%len(unclear)],.20)):
  loss=weight*new_loss(row);total+=float(loss.detach());loss.backward()
 for row,weight in ((recent[(step-1)%len(recent)],.15),(protected[(step-1)%len(protected)],.35)):
  loss=weight*distillation(row);total+=float(loss.detach());loss.backward()
 torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True);optimizer.step();steps=step
 if step%8==0:print(json.dumps(dict(phase='warmup',step=step,loss=total,projection_norm=float(projection.weight.detach().norm()))),flush=True)
 if step%16:continue
 hits=exact(protected);development=sum(exact(dev));retained=known()
 preserved=all(not old or new for old,new in zip(initial_hits,hits))
 record=dict(step=step,old=sum(hits),old_total=len(protected),baseline_correct_preserved=preserved,dev=development,dev_total=len(dev),known_meanings_retained=retained,seconds=round(time.monotonic()-started,1))
 history.append(record);(R/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8');print(json.dumps(record),flush=True)
 if preserved and retained and development>best_dev:
  safe=copy.deepcopy(projection.state_dict());best_dev=development;selected=step
 if sum(hits)<75:break
projection.load_state_dict(safe);guard.verify()
for name,value in source.state_dict().items():assert torch.equal(value.cpu(),base['encoder_checkpoint']['weights'][name]),name
for name,value in base['generator_weights'].items():assert torch.equal(value,decoder.state_dict()[name].cpu()),name
after=generate(held,'held-after');hits=exact(protected);retained=known()
cp={**base,'format':'tsi_matrix_memory_readout_v1','natural_definition_entries':True,'generator_weights':{k:v.detach().cpu().clone() for k,v in decoder.state_dict().items()},'parent_checkpoint_sha256':parent['sha256'],'training_stage':'matrix_projection_warmup'}
target=R/'candidate.pt';torch.save(cp,target)
cached=W/'matrix-memory-training-20261025-v1'
assert json.loads((cached/'data.json').read_text(encoding='utf-8'))['held']==json.loads(json.dumps(held))
before=json.loads((cached/'held-before.json').read_text(encoding='utf-8'))
result=dict(parent_sha256=parent['sha256'],steps=steps,selected_step=selected,old_before=initial_old,old_after=sum(hits),old_total=len(protected),baseline_correct_preserved=all(not old or new for old,new in zip(initial_hits,hits)),dev_before=initial_dev,dev_after=sum(exact(dev)),dev_total=len(dev),held_before=sum(r['exact'] for r in before),held_after=sum(r['exact'] for r in after),held_total=len(held),held_complete_pairs_after=sum(after[offset+2*i]['exact'] and after[offset+2*i+1]['exact'] for offset in (0,14) for i in range(5)),known_meanings_retained=retained,original_encoder_and_decoder_weights_unchanged=True,frozen_logic_unchanged=guard.verify(),trainable_parameters=1344,checkpoint='candidate.pt',sha256=hashlib.sha256(target.read_bytes()).hexdigest(),production_changed=False,qualifies_for_deployment=all(hits) and retained and all(r['exact'] for r in after),answers=after)
(R/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in result.items() if k!='answers'}),flush=True)
