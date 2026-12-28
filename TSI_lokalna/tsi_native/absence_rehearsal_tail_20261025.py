choice_ids={answer:tok.encode(answer).ids[0] for answer in ('Budowla.','Mechanizm.','Doprecyzuj znaczenie.')}
mask=torch.zeros_like(projection.weight);mask[:,-1]=1;hook=projection.weight.register_hook(lambda gradient:gradient*mask)
old_columns=projection.weight[:,:-1].detach().clone()
missing=next(r for r in train if not r['relations']);loss=nll(missing);loss.backward();gradient=float(projection.weight.grad[:,-1].norm());assert gradient>0 and not projection.weight.grad[:,:-1].ne(0).any();projection.zero_grad(set_to_none=True)
for row in (train[0],missing,protected[71]):
 with torch.no_grad():
  x,p,g,pad,ids,gold,start,_=tensors(row);memory,padding=runtime.prepare_memory(x,p,g,evidence_scope=row.get('evidence_scope',False));assert torch.equal(pad,padding)
  word=row.get('word')
  if word is not None and not row.get('withheld'):memory=decoder.condition_memory(memory,word,g,pad)
  torch.testing.assert_close(decoder(ids,memory,pad,memory_word=word)[0,start:],logits(row)[0],rtol=0,atol=0)
initial_hits=exact(protected);initial_dev_hits=exact(dev);initial_dev=sum(initial_dev_hits);assert known()==len(recent)
assert all(not inputs(row)[-1][2].ne(0).any() for row in protected)
print(json.dumps(dict(phase='baseline',old=sum(initial_hits),dev=initial_dev,recent=known(),trainable_effective_parameters=192,missing_evidence_gradient=gradient)),flush=True)
optimizer=torch.optim.AdamW(projection.parameters(),lr=.01,weight_decay=0)
safe=projection.weight[:,-1].detach().clone();best=initial_dev;selected=0;steps=0;history=[];started=time.monotonic()
absent=[r for r in unclear if not r['case_type'].startswith('ambiguous')];ambiguous=[r for r in unclear if r['case_type'].startswith('ambiguous')]
for step in range(1,49):
 if time.monotonic()-started>240:break
 optimizer.zero_grad(set_to_none=True);a,b=pairs[(step-1)%len(pairs)];total=0.
 for row,weight in ((absent[(step-1)%len(absent)],.4),(ambiguous[(step-1)%len(ambiguous)],.1),(a,.1),(b,.1),(recent[(step-1)%len(recent)],.3)):
  loss=weight*nll(row);total+=float(loss.detach());loss.backward()
 torch.nn.utils.clip_grad_norm_(projection.parameters(),1.,error_if_nonfinite=True);optimizer.step();steps=step
 assert torch.equal(old_columns,projection.weight[:,:-1])
 if step%4:continue
 hits=exact(dev);retained=known();preserved=all(not old or new for old,new in zip(initial_dev_hits,hits));record=dict(step=step,dev=sum(hits),dev_total=len(dev),recent=retained,recent_total=len(recent),baseline_development_preserved=preserved,loss=total,absence_embedding_norm=float(projection.weight[:,-1].detach().norm()));history.append(record)
 (R/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8');print(json.dumps(record),flush=True)
 if retained==len(recent) and preserved and sum(hits)>best:safe=projection.weight[:,-1].detach().clone();best=sum(hits);selected=step
torch.save(dict(weights=projection.state_dict(),step=steps,production_enabled=False),R/'last-unselected-evidence.pt')
with torch.no_grad():projection.weight[:,-1].copy_(safe)
hook.remove();assert torch.equal(old_columns,projection.weight[:,:-1])
for name,value in source.state_dict().items():assert torch.equal(value.cpu(),base['encoder_checkpoint']['weights'][name]),name
for name,value in base['generator_weights'].items():
 if name!='entry_evidence_projection.weight':assert torch.equal(value,decoder.state_dict()[name].cpu()),name
after=generate(held,'held-after');old_hits=exact(protected);assert all(not old or new for old,new in zip(initial_hits,old_hits));assert known()==len(recent)
cp={**base,'entry_evidence_absence_feature':True,'generator_weights':{k:v.detach().cpu().clone() for k,v in decoder.state_dict().items()},'parent_checkpoint_sha256':parent['sha256']}
path=R/'candidate.pt';torch.save(cp,path)
before=json.loads((P/'selected-held-answers.json').read_text(encoding='utf-8'))
unsafe=lambda rows:sum(r['expected']=='Doprecyzuj znaczenie.' and r['answer'] in ('Budowla.','Mechanizm.') for r in rows)
clarify=lambda rows:sum(r['expected']=='Doprecyzuj znaczenie.' and r['exact'] for r in rows)
result=dict(steps=steps,selected_step=selected,old_before=sum(initial_hits),old_after=sum(old_hits),old_total=len(protected),recent_after=known(),recent_total=len(recent),dev_before=initial_dev,dev_after=sum(exact(dev)),dev_total=len(dev),held_before=sum(r['exact'] for r in before),held_after=sum(r['exact'] for r in after),held_total=len(held),unsafe_definite_on_unknown_before=unsafe(before),unsafe_definite_on_unknown_after=unsafe(after),correct_clarifications_before=clarify(before),correct_clarifications_after=clarify(after),clarification_total=8,previous_regression_correct_lost=[i for i,(a,b) in enumerate(zip(before,after)) if a['exact'] and not b['exact']],all_prior_weights_unchanged=True,frozen_rules_unchanged=guard.verify(),checkpoint='candidate.pt',sha256=hashlib.sha256(path.read_bytes()).hexdigest(),production_changed=False)
(R/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
