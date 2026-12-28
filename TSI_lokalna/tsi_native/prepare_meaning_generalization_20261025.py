from pathlib import Path
W=Path(__file__).resolve().parent
script=(W/'train_meaning_recovery_20261025.py').read_text(encoding='utf-8')
script=script.replace("R=W/'meaning-recovery-20261025-v1'","R=W/'meaning-generalization-20261025-v1'")
script=script.replace("P=W/'pairwise-meaning-20261025-v1'","P=W/'meaning-recovery-20261025-v1'")
start=script.index('prior=json.loads(');end=script.index('protocol=dict(',start)
data='''from meaning_generalization_data_20261025 import datasets
dataset=datasets(form);train=dataset['train'];pairs=dataset['pairs'];unclear=dataset['unclear'];dev=dataset['dev'];held=dataset['held']
original_new=json.loads((W/'source-contrast-20261025-v1/data.json').read_text(encoding='utf-8'))['train']
previous=json.loads((W/'fact-binding-20261025-v1/data.json').read_text(encoding='utf-8'));protected=previous['protected']
prior_pairs=json.loads((W/'pairwise-meaning-20261025-v1/data.json').read_text(encoding='utf-8'))['train'][:16]
(R/'dataset-split.json').write_text(json.dumps(dict(train_entities=['zamek','glip','vopa','rund'],dev_entities=['piv'],held_entities=['rovek','fim'],train_n=len(train),dev_n=len(dev),held_n=len(held),ground_truth='unique meaning of the requested entity; ignore unrelated entities; repeated identical values are consistent; absent or multiple values require clarification',definitions_scope='local exercise, not global facts'),ensure_ascii=False,indent=2),encoding='utf-8')
'''
script=script[:start]+data+script[end:]
script=script.replace('max_seconds=420,max_steps=12','max_seconds=600,max_steps=32')
script=script.replace("objective='Target remaining old errors and reversed ambiguous meanings while preserving complete source-contrast pairs; fresh headwords held out'","objective='Generalize entity-specific source meanings, distractors, source order, repeated evidence, paraphrases and uncertainty; retain prior responses'")
script=script.replace("dict(train=train,held=held,protected=protected)","dict(train=train,dev=dev,held=held,protected=protected)")
script=script[:script.index('encparams=[p for p in source.parameters()')]
script+='''
encparams=[p for p in source.parameters() if p.requires_grad];heads=[p for m in (decoder.status_hidden,decoder.status_output) for p in m.parameters() if p.requires_grad];head_ids={id(p) for p in heads};decparams=[p for p in decoder.parameters() if p.requires_grad and id(p) not in head_ids];params=encparams+decparams+heads
optimizer=torch.optim.AdamW([dict(params=encparams,lr=1e-7),dict(params=decparams,lr=2e-5),dict(params=heads,lr=2e-5)],weight_decay=0)
def nll(row,old=False):
 z,gold,_=logits(row);loss=F.cross_entropy(z,gold,reduction='none')
 if old:
  weights=torch.where(z.detach().argmax(-1)!=gold,4.,1.);return (loss*weights).sum()/weights.sum()
 return loss.mean()
def known():return all(exact(original_new)) and all(exact(prior_pairs))
def generate(rows,label,limit=32):
 output=[]
 for i,row in enumerate(rows):
  extra={};word=row.get('word')
  if word is not None:extra['readout_word' if row.get('withheld') else 'memory_word']=word
  answer=runtime.answer(row['prompt'],decoder_text=row['decoder_prompt'],max_new_tokens=limit,**extra)['text']
  output.append(dict(question=row.get('question'),sources=row.get('sources'),case_type=row.get('case_type'),expected=row['answer'],answer=answer,exact=answer==row['answer']))
  (R/(label+'.json')).write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf-8')
  if (i+1)%7==0:print(json.dumps(dict(phase=label,done=i+1,total=len(rows))),flush=True)
 return output
initial_old=sum(exact(protected));initial_dev=sum(exact(dev));assert known()
before=generate(held,'held-before');print(json.dumps(dict(phase='baseline',old=initial_old,old_total=83,dev=initial_dev,dev_total=len(dev),held=sum(r['exact'] for r in before),held_total=len(held))),flush=True)
pair_order=list(range(len(pairs)));rng.shuffle(pair_order);unclear_order=list(range(len(unclear)));rng.shuffle(unclear_order)
safe=(copy.deepcopy(source.state_dict()),copy.deepcopy(decoder.state_dict()));best_dev=initial_dev;best_old=initial_old;selected=0;steps=0;failed=[i for i,v in enumerate(exact(protected)) if not v];history=[];started=time.monotonic()
for step in range(1,33):
 if time.monotonic()-started>600:break
 optimizer.zero_grad(set_to_none=True);a,b=pairs[pair_order[(step-1)%len(pair_order)]];total=0.
 for correct,wrong in ((a,b),(b,a)):
  c=nll(correct);w=nll(dict(correct,answer=wrong['answer']));value=.15*c+.05*F.softplus(.5+c-w);total+=float(value.detach());value.backward()
 value=.1*nll(unclear[unclear_order[(step-1)%len(unclear_order)]]);total+=float(value.detach());value.backward()
 old_indices=[failed[(step-1)%len(failed)] if failed else (step-1)%56,56+(step-1)%27]
 for i in old_indices:
  value=.25*nll(protected[i],old=True);total+=float(value.detach());value.backward()
 torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True);optimizer.step();guard.verify();steps=step
 if step%4==0:print(json.dumps(dict(phase='learning',step=step,loss=total)),flush=True)
 if step%8:continue
 hits=exact(protected);failed=[i for i,v in enumerate(hits) if not v];development=sum(exact(dev));retained_known=known()
 row=dict(step=step,old=sum(hits),old_total=83,dev=development,dev_total=len(dev),known_meanings_retained=retained_known,failed_indices=failed,seconds=round(time.monotonic()-started,1));history.append(row);print(json.dumps(row),flush=True)
 (R/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8')
 if retained_known and sum(hits)>=initial_old and (development>best_dev or development==best_dev and sum(hits)>best_old):
  safe=(copy.deepcopy(source.state_dict()),copy.deepcopy(decoder.state_dict()));best_dev=development;best_old=sum(hits);selected=step
 if sum(hits)<75:break
source.load_state_dict(safe[0]);decoder.load_state_dict(safe[1]);guard.verify()
for key,value in frozen_head.items():assert torch.equal(value,decoder.state_dict()[key].detach().cpu()),key
after=generate(held,'held-after');old_hits=exact(protected);retained_known=known()
cp={**base,'encoder_checkpoint':{**base['encoder_checkpoint'],'weights':{k:v.detach().cpu().clone() for k,v in source.state_dict().items()}},'generator_weights':{k:v.detach().cpu().clone() for k,v in decoder.state_dict().items()},'parent_checkpoint_sha256':parent['sha256']}
target=R/'candidate.pt';torch.save(cp,target)
def paired_correct(answers):
 # Each held entity has five adjacent opposite-meaning pairs, then four U cases.
 return sum(answers[offset+2*i]['exact'] and answers[offset+2*i+1]['exact'] for offset in range(0,len(answers),14) for i in range(5))
result=dict(parent_sha256=parent['sha256'],steps=steps,selected_step=selected,train_n=len(train),dev_before=initial_dev,dev_after=sum(exact(dev)),dev_total=len(dev),old_before=initial_old,old_after=sum(old_hits),old_total=83,held_before=sum(r['exact'] for r in before),held_after=sum(r['exact'] for r in after),held_total=len(held),held_complete_pairs_before=paired_correct(before),held_complete_pairs_after=paired_correct(after),held_pair_total=10,known_meanings_retained=retained_known,answers=after,checkpoint='candidate.pt',sha256=hashlib.sha256(target.read_bytes()).hexdigest(),frozen_logic_unchanged=guard.verify(),production_changed=False,qualifies_for_deployment=all(old_hits) and retained_known and all(r['exact'] for r in after))
(R/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in result.items() if k!='answers'},ensure_ascii=False),flush=True)
'''
(W/'train_meaning_generalization_20261025.py').write_text(script,encoding='utf-8')
print('Prepared 56 training examples, separate 14-case development set and fixed 28-case held-out evaluation; prior abilities protected.')
