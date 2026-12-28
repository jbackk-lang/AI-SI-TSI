# Appended by the explicit preparer; no training data is downloaded.
projection=decoder.entry_evidence_projection;cached_inputs={}
assert sum(p.numel() for p in projection.parameters())==74304
assert [n for n,p in decoder.named_parameters() if p.requires_grad]==['entry_evidence_projection.weight']
def inputs(row):
 x,p,g,pad,ids,gold,start,_=tensors(row)
 if row['prompt'] not in cached_inputs:
  with torch.inference_mode(False),torch.no_grad():
   h=[c.represent(x,p,g)[1] for c in source.cores];memory=torch.cat(h,1)
   route=entry_token_weights(source,decoder.entry_address,x,p);route=torch.cat((route,route),1).unsqueeze(-1)
   memory=memory+decoder.entry_memory_projection(memory)*route
   summary,coverage=entry_evidence_features(source,decoder.entry_address,x,p)
   coverage=torch.cat((coverage,coverage),1).unsqueeze(-1)
   cached_inputs[row['prompt']]=memory.detach(),summary.detach(),coverage.detach()
 return g,pad,ids,gold,start,cached_inputs[row['prompt']]
def logits(row):
 g,pad,ids,gold,start,(memory,summary,coverage)=inputs(row)
 memory=memory+projection(summary)[:,None,:]*coverage
 word=row.get('word')
 if word is not None and not row.get('withheld'):memory=decoder.condition_memory(memory,word,g,pad)
 return decoder(ids,memory,pad,memory_word=word)[0,start:],gold
@torch.inference_mode()
def exact(rows):return [bool(torch.equal(z.argmax(-1),g)) for row in rows for z,g in [logits(row)]]
def known():return sum(exact(recent))
def nll(row):
 z,g=logits(row);return F.cross_entropy(z,g)
def generate(rows,label):
 results=[]
 for i,row in enumerate(rows):
  answer=runtime.answer(row['prompt'],decoder_text=row['decoder_prompt'],max_new_tokens=32)['text']
  results.append(dict(question=row['question'],sources=row['sources'],expected=row['answer'],answer=answer,exact=answer==row['answer']))
  (R/(label+'.json')).write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
  if (i+1)%7==0:print(json.dumps(dict(phase=label,done=i+1,total=len(rows))),flush=True)
 return results
# Verify the summary distinguishes repeated agreement and alternative values,
# while remaining invariant to source order.
summaries=[]
for facts in (['Nefir to minerał.','Nefir to minerał.'],['Nefir to minerał.','Nefir to urządzenie.'],['Nefir to urządzenie.','Nefir to minerał.']):
 row=meaning_form(facts,'Co oznacza nefir?','Doprecyzuj znaczenie.')
 x,p,*_=tensors(row)
 with torch.no_grad():summaries.append(entry_evidence_features(source,decoder.entry_address,x,p)[0])
width=source.cores[1].width
assert float(summaries[0][:,width:2*width].max())<1e-10
assert float(summaries[1][:,width:2*width].sum())>.1
torch.testing.assert_close(summaries[1],summaries[2],rtol=1e-6,atol=1e-6)
for row in (train[0],train[3],protected[71]):
 with torch.no_grad():
  x,p,g,pad,ids,gold,start,_=tensors(row);memory,padding=runtime.prepare_memory(x,p,g);assert torch.equal(pad,padding)
  word=row.get('word')
  if word is not None and not row.get('withheld'):memory=decoder.condition_memory(memory,word,g,pad)
  torch.testing.assert_close(decoder(ids,memory,pad,memory_word=word)[0,start:],logits(row)[0],rtol=0,atol=0)
(R/'input-verification.json').write_text(json.dumps(dict(repeated_agreement_variance_zero=True,alternative_values_variance_positive=True,source_order_invariant=True,cached_path_identical=True),indent=2),encoding='utf-8')
initial_hits=exact(protected);initial_dev=sum(exact(dev));initial_known=known()
assert all(not inputs(row)[-1][2].ne(0).any() for row in protected)
before=generate(held,'held-before');print(json.dumps(dict(phase='baseline',old=sum(initial_hits),dev=initial_dev,recent=initial_known,recent_total=len(recent),held=sum(r['exact'] for r in before))),flush=True)
optimizer=torch.optim.AdamW(projection.parameters(),lr=5e-4,weight_decay=0)
safe=copy.deepcopy(projection.state_dict());best_dev=initial_dev;selected=0;steps=0;history=[];started=time.monotonic();order=list(range(len(pairs)));rng.shuffle(order)
for step in range(1,65):
 if time.monotonic()-started>360:break
 optimizer.zero_grad(set_to_none=True);a,b=pairs[order[(step-1)%len(order)]];total=0.
 for row,weight in ((a,.1),(b,.1),(unclear[(step-1)%len(unclear)],.5),(recent[(step-1)%len(recent)],.3)):
  loss=weight*nll(row);total+=float(loss.detach());loss.backward()
 torch.nn.utils.clip_grad_norm_(projection.parameters(),1.,error_if_nonfinite=True);optimizer.step();steps=step;guard.verify()
 if step%8:continue
 development=sum(exact(dev));retained=known();record=dict(step=step,dev=development,dev_total=len(dev),recent=retained,recent_total=len(recent),loss=total,seconds=round(time.monotonic()-started,1));history.append(record)
 (R/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8');print(json.dumps(record),flush=True)
 if retained==len(recent) and development>best_dev:safe=copy.deepcopy(projection.state_dict());best_dev=development;selected=step
torch.save(dict(weights=projection.state_dict(),step=steps,production_enabled=False),R/'last-unselected-evidence.pt');projection.load_state_dict(safe)
for name,value in source.state_dict().items():assert torch.equal(value.cpu(),base['encoder_checkpoint']['weights'][name]),name
for name,value in base['generator_weights'].items():assert torch.equal(value,decoder.state_dict()[name].cpu()),name
after=generate(held,'held-after');hits=exact(protected);retained=known();assert all(not old or new for old,new in zip(initial_hits,hits))
cp={**base,'entry_evidence_summary':True,'generator_weights':{k:v.detach().cpu().clone() for k,v in decoder.state_dict().items()},'parent_checkpoint_sha256':parent['sha256']}
path=R/'candidate.pt';torch.save(cp,path)
unsafe=lambda rows:sum(r['expected']=='Doprecyzuj znaczenie.' and r['answer'] in ('Budowla.','Mechanizm.') for r in rows)
result=dict(steps=steps,selected_step=selected,old_before=sum(initial_hits),old_after=sum(hits),old_total=len(protected),baseline_correct_preserved=True,dev_before=initial_dev,dev_after=sum(exact(dev)),dev_total=len(dev),recent_before=initial_known,recent_after=retained,recent_total=len(recent),held_before=sum(r['exact'] for r in before),held_after=sum(r['exact'] for r in after),held_total=len(held),unsafe_definite_on_unknown_before=unsafe(before),unsafe_definite_on_unknown_after=unsafe(after),frozen_parent_weights_unchanged=True,frozen_rules_unchanged=guard.verify(),checkpoint='candidate.pt',sha256=hashlib.sha256(path.read_bytes()).hexdigest(),production_changed=False)
(R/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
