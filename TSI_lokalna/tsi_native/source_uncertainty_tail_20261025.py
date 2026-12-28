# Only this explicitly source-bound task enables the no-evidence learning path.
choice_ids={answer:tok.encode(answer).ids[0] for answer in ('Budowla.','Mechanizm.','Doprecyzuj znaczenie.')};assert len(set(choice_ids.values()))==3
missing=next(row for row in train if not row['relations'])
loss=nll(missing);loss.backward();missing_gradient=float(projection.weight.grad[:,-1].norm());assert missing_gradient>0
projection.zero_grad(set_to_none=True)
for row in (train[0],missing,protected[71]):
 with torch.no_grad():
  x,p,g,pad,ids,gold,start,_=tensors(row);memory,padding=runtime.prepare_memory(x,p,g,evidence_scope=row.get('evidence_scope',False));assert torch.equal(pad,padding)
  word=row.get('word')
  if word is not None and not row.get('withheld'):memory=decoder.condition_memory(memory,word,g,pad)
  torch.testing.assert_close(decoder(ids,memory,pad,memory_word=word)[0,start:],logits(row)[0],rtol=0,atol=0)
(R/'input-verification.json').write_text(json.dumps(dict(missing_evidence_projection_gradient=missing_gradient,cached_path_identical=True,ordinary_chat_scope_off=True,new_scope_column_initially_zero=not bool(projection.weight[:,-1].ne(0).any())),indent=2),encoding='utf-8')
initial_hits=exact(protected);initial_dev_hits=exact(dev);initial_dev=sum(initial_dev_hits);initial_known=known();assert initial_known==len(recent)
assert all(not inputs(row)[-1][2].ne(0).any() for row in protected)
print(json.dumps(dict(phase='baseline',old=sum(initial_hits),dev=initial_dev,recent=initial_known,no_evidence_gradient=missing_gradient)),flush=True)
optimizer=torch.optim.AdamW(projection.parameters(),lr=4e-4,weight_decay=0)
safe=copy.deepcopy(projection.state_dict());best_dev=initial_dev;selected=0;steps=0;history=[];started=time.monotonic();order=list(range(len(pairs)));rng.shuffle(order)
ambiguous=[r for r in unclear if r['case_type'].startswith('ambiguous')];absent=[r for r in unclear if not r['case_type'].startswith('ambiguous')]
for step in range(1,97):
 if time.monotonic()-started>420:break
 optimizer.zero_grad(set_to_none=True);a,b=pairs[order[(step-1)%len(order)]];total=0.
 for row,weight in ((a,.15),(b,.15),(ambiguous[(step-1)%len(ambiguous)],.2),(absent[(step-1)%len(absent)],.2),(recent[(step-1)%len(recent)],.3)):
  value=weight*nll(row);total+=float(value.detach());value.backward()
 torch.nn.utils.clip_grad_norm_(projection.parameters(),1.,error_if_nonfinite=True);optimizer.step();steps=step;guard.verify()
 if step%8:continue
 hits=exact(dev);development=sum(hits);retained=known();preserved=all(not old or new for old,new in zip(initial_dev_hits,hits))
 record=dict(step=step,dev=development,dev_total=len(dev),recent=retained,recent_total=len(recent),baseline_development_answers_preserved=preserved,loss=total,seconds=round(time.monotonic()-started,1));history.append(record)
 (R/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8');print(json.dumps(record),flush=True)
 if retained==len(recent) and preserved and development>best_dev:safe=copy.deepcopy(projection.state_dict());best_dev=development;selected=step
torch.save(dict(weights=projection.state_dict(),step=steps,production_enabled=False),R/'last-unselected-evidence.pt');projection.load_state_dict(safe)
for name,value in source.state_dict().items():assert torch.equal(value.cpu(),base['encoder_checkpoint']['weights'][name]),name
for name,value in base['generator_weights'].items():
 if name=='entry_evidence_projection.weight':continue
 assert torch.equal(value,decoder.state_dict()[name].cpu()),name
after=generate(held,'held-after');old_hits=exact(protected);retained=known();assert all(not old or new for old,new in zip(initial_hits,old_hits))
cp={**base,'entry_evidence_scope_feature':True,'generator_weights':{k:v.detach().cpu().clone() for k,v in decoder.state_dict().items()},'parent_checkpoint_sha256':parent['sha256']}
path=R/'candidate.pt';torch.save(cp,path)
before=json.loads((P/'held-after.json').read_text(encoding='utf-8'));assert len(before)==len(after)
unsafe=lambda rows:sum(r['expected']=='Doprecyzuj znaczenie.' and r['answer'] in ('Budowla.','Mechanizm.') for r in rows)
unclear_correct=lambda rows:sum(r['expected']=='Doprecyzuj znaczenie.' and r['exact'] for r in rows)
result=dict(steps=steps,selected_step=selected,old_before=sum(initial_hits),old_after=sum(old_hits),old_total=len(protected),baseline_correct_preserved=True,dev_before=initial_dev,dev_after=sum(exact(dev)),dev_total=len(dev),recent_before=initial_known,recent_after=retained,recent_total=len(recent),held_before=sum(r['exact'] for r in before),held_after=sum(r['exact'] for r in after),held_total=len(held),unsafe_definite_on_unknown_before=unsafe(before),unsafe_definite_on_unknown_after=unsafe(after),correct_clarifications_before=unclear_correct(before),correct_clarifications_after=unclear_correct(after),clarification_total=8,requires_explicit_source_task_for_missing_evidence=True,scope_column_gradient_verified=missing_gradient,frozen_encoder_and_decoder_body_unchanged=True,frozen_rules_unchanged=guard.verify(),checkpoint='candidate.pt',sha256=hashlib.sha256(path.read_bytes()).hexdigest(),production_changed=False)
(R/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
