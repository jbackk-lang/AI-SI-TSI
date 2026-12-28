from pathlib import Path
W=Path(__file__).resolve().parent
script=(W/'train_pairwise_meaning_20261025.py').read_text(encoding='utf-8')
script=script.replace("R=W/'pairwise-meaning-20261025-v1'","R=W/'meaning-recovery-20261025-v1'")
script=script.replace("P=W/'source-consolidation-20261025-v1'","P=W/'pairwise-meaning-20261025-v1'")
old='train=[row for pair in pairs for row in pair]+unclear;monitor=train'
new='''base_pairs=pairs[:]
reverse_unclear=[form([b['sources'][0],a['sources'][0]],a['question'],clarify) for a,b in base_pairs]
for word in ('zamek','glip','frel','koda'):
 q=f'Objaśnij znaczenie słowa {word}.'
 pairs.append((form([word.capitalize()+' to budowla.'],q,'Budowla.'),form([word.capitalize()+' to mechanizm.'],q,'Mechanizm.')))
train=[row for pair in pairs for row in pair]+unclear+reverse_unclear;monitor=train'''
assert old in script;script=script.replace(old,new)
script=script.replace("('nef','zog','lum')","('daz','vuk','rin')")
script=script.replace('assert len(pairs)==8 and len(train)==32 and len(held)==18','assert len(base_pairs)==8 and len(pairs)==12 and len(train)==48 and len(held)==18')
script=script.replace('max_seconds=600,max_steps=24','max_seconds=420,max_steps=12')
script=script.replace("objective='Counter majority-answer bias through paired source-conditioned likelihood margins, unknown/ambiguous sources and old-answer replay'","objective='Target remaining old errors and reversed ambiguous meanings while preserving complete source-contrast pairs; fresh headwords held out'")
script=script[:script.index('encparams=[p for p in source.parameters()')]
script+='''
encparams=[p for p in source.parameters() if p.requires_grad];heads=[p for m in (decoder.status_hidden,decoder.status_output) for p in m.parameters() if p.requires_grad];head_ids={id(p) for p in heads};decparams=[p for p in decoder.parameters() if p.requires_grad and id(p) not in head_ids];params=encparams+decparams+heads
optimizer=torch.optim.AdamW([dict(params=encparams,lr=1e-7),dict(params=decparams,lr=1e-5),dict(params=heads,lr=2e-5)],weight_decay=0)
def nll(row):
 z,gold,_=logits(row);return F.cross_entropy(z,gold)
def pair_score():
 hits=exact([r for pair in base_pairs for r in pair]);return sum(hits[2*i] and hits[2*i+1] for i in range(len(base_pairs)))
def generate(rows,limit=24):
 output=[]
 for row in rows:
  extra={};word=row.get('word')
  if word is not None:extra['readout_word' if row.get('withheld') else 'memory_word']=word
  answer=runtime.answer(row['prompt'],decoder_text=row['decoder_prompt'],max_new_tokens=limit,**extra)['text']
  output.append(dict(question=row.get('question'),sources=row.get('sources'),expected=row['answer'],answer=answer,exact=answer==row['answer']))
 return output
old_hits=exact(protected);initial_old=sum(old_hits);failed=[i for i,v in enumerate(old_hits) if not v];initial_failed=failed[:];assert pair_score()==8 and all(exact(original_new))
safe=(copy.deepcopy(source.state_dict()),copy.deepcopy(decoder.state_dict()));best_old=initial_old;selected=0;steps=0;history=[];started=time.monotonic()
print(json.dumps(dict(phase='initial',old=initial_old,old_total=83,failed_indices=failed,complete_pairs=8)),flush=True)
for step in range(1,13):
 if time.monotonic()-started>420:break
 optimizer.zero_grad(set_to_none=True);total=0.;pair=pairs[(step-1)%len(pairs)]
 for row in pair:
  value=.1*nll(row);total+=float(value.detach());value.backward()
 value=.1*nll(reverse_unclear[(step-1)%len(reverse_unclear)]);total+=float(value.detach());value.backward()
 indices=list(dict.fromkeys([failed[(step-1)%len(failed)],failed[step%len(failed)]])) if failed else [(step-1)%56]
 if step%4==0:indices.append(56+(step-1)%27)
 for i in indices:
  value=(.7/len(indices))*nll(protected[i]);total+=float(value.detach());value.backward()
 torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True);optimizer.step();guard.verify();steps=step
 if step%4:continue
 old_hits=exact(protected);failed=[i for i,v in enumerate(old_hits) if not v];new_hits=exact(original_new);score=pair_score();ambiguity=sum(exact(reverse_unclear))
 record=dict(step=step,old=sum(old_hits),old_total=83,new=sum(new_hits),new_total=4,complete_pairs=score,pair_total=8,reversed_ambiguity=ambiguity,reversed_total=8,failed_indices=failed,seconds=round(time.monotonic()-started,1));history.append(record);print(json.dumps(record),flush=True)
 (R/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8')
 if all(new_hits) and score==8 and sum(old_hits)>best_old:
  safe=(copy.deepcopy(source.state_dict()),copy.deepcopy(decoder.state_dict()));best_old=sum(old_hits);selected=step
 if sum(old_hits)<60:break
 if all(old_hits) and all(new_hits) and score==8 and ambiguity==8:break
source.load_state_dict(safe[0]);decoder.load_state_dict(safe[1]);guard.verify()
for key,value in frozen_head.items():assert torch.equal(value,decoder.state_dict()[key].detach().cpu()),key
answers=generate(original_new);transfer=generate(held);retained=sum(exact(protected));score=pair_score();reversed_score=sum(exact(reverse_unclear))
restored_examples=generate([protected[i] for i in initial_failed],limit=128)
cp={**base,'encoder_checkpoint':{**base['encoder_checkpoint'],'weights':{k:v.detach().cpu().clone() for k,v in source.state_dict().items()}},'generator_weights':{k:v.detach().cpu().clone() for k,v in decoder.state_dict().items()},'parent_checkpoint_sha256':parent['sha256']}
target=R/'candidate.pt';torch.save(cp,target)
result=dict(parent_sha256=parent['sha256'],steps=steps,selected_step=selected,old_before=initial_old,old_after=retained,old_total=83,pairs_after=score,pair_total=8,new_after=sum(r['exact'] for r in answers),new_total=4,reversed_ambiguity=reversed_score,reversed_total=8,fresh_exact=sum(r['exact'] for r in transfer),fresh_total=len(held),answers=answers,fresh_answers=transfer,old_actual_examples=restored_examples,old_actual_correct=sum(r['exact'] for r in restored_examples),old_actual_total=len(restored_examples),checkpoint='candidate.pt',sha256=hashlib.sha256(target.read_bytes()).hexdigest(),frozen_logic_unchanged=guard.verify(),production_changed=False,qualifies_for_deployment=retained==83 and score==8 and reversed_score==8 and all(r['exact'] for r in answers) and all(r['exact'] for r in transfer) and all(r['exact'] for r in restored_examples))
(R/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False),flush=True)
'''
(W/'train_meaning_recovery_20261025.py').write_text(script,encoding='utf-8')
print('Prepared targeted recovery, reversed-order ambiguity practice and fresh held-out headwords; live model unchanged.')
