from pathlib import Path
W=Path(__file__).resolve().parent
script=(W/'train_source_consolidation_20261025.py').read_text(encoding='utf-8')
script=script.replace("R=W/'source-consolidation-20261025-v1'","R=W/'pairwise-meaning-20261025-v1'")
script=script.replace("P=W/'source-contrast-20261025-v1'","P=W/'source-consolidation-20261025-v1'")
start=script.index('from meaning_network import MeaningNetwork');end=script.index('protocol=dict(',start)
data='''prior=json.loads((W/'source-contrast-20261025-v1/data.json').read_text(encoding='utf-8'));original_new=prior['train'];previous=json.loads((W/'fact-binding-20261025-v1/data.json').read_text(encoding='utf-8'));protected=previous['protected']
clarify='Doprecyzuj znaczenie.';pairs=[];unclear=[]
for word in ('zamek','glip','frel','koda'):
 for variant in (0,1):
  question=f'Co oznacza {word}?' if variant==0 else f'Wyjaśnij słowo {word}.'
  prefix='' if variant==0 else 'Opis: '
  a=prefix+word.capitalize()+' to budowla.';b=prefix+word.capitalize()+' to mechanizm.'
  pairs.append((form([a],question,'Budowla.'),form([b],question,'Mechanizm.')))
  unclear.extend([form([],question,clarify),form([a,b],question,clarify)])
train=[row for pair in pairs for row in pair]+unclear;monitor=train
# Fresh headwords and changed question/source forms: never used for fitting.
held=[]
for word in ('nef','zog','lum'):
 for sense,answer in (('budowla','Budowla.'),('mechanizm','Mechanizm.')):
  held.extend([form([word.capitalize()+' to '+sense+'.'],f'Co oznacza {word}?',answer),form(['Opis: '+word.capitalize()+' to '+sense+'.'],f'Jakie znaczenie ma tutaj {word}?',answer)])
 held.extend([form([],f'Co oznacza {word}?',clarify),form([word.capitalize()+' to mechanizm.',word.capitalize()+' to budowla.'],f'Co oznacza {word}?',clarify)])
assert len(pairs)==8 and len(train)==32 and len(held)==18
'''
script=script[:start]+data+script[end:]
script=script.replace('max_seconds=480,max_steps=16','max_seconds=600,max_steps=24')
script=script.replace("objective='Preserve four source contrasts while restoring old answers; jointly recalibrate learned readout, augment paraphrases, evaluate fresh sources'","objective='Counter majority-answer bias through paired source-conditioned likelihood margins, unknown/ambiguous sources and old-answer replay'")
script=script[:script.index('encparams=[p for p in source.parameters()')]
script+='''
encparams=[p for p in source.parameters() if p.requires_grad];heads=[p for m in (decoder.status_hidden,decoder.status_output) for p in m.parameters() if p.requires_grad];head_ids={id(p) for p in heads};decparams=[p for p in decoder.parameters() if p.requires_grad and id(p) not in head_ids];params=encparams+decparams+heads
optimizer=torch.optim.AdamW([dict(params=encparams,lr=1e-7),dict(params=decparams,lr=2e-5),dict(params=heads,lr=2e-5)],weight_decay=0)
def nll(row):
 z,gold,_=logits(row);return F.cross_entropy(z,gold)
def pair_score():
 hits=exact([r for pair in pairs for r in pair]);return sum(hits[2*i] and hits[2*i+1] for i in range(len(pairs)))
def generate(rows):
 output=[]
 for row in rows:
  extra={};word=row.get('word')
  if word is not None:extra['readout_word' if row.get('withheld') else 'memory_word']=word
  answer=runtime.answer(row['prompt'],decoder_text=row['decoder_prompt'],max_new_tokens=24,**extra)['text']
  output.append(dict(question=row.get('question'),sources=row.get('sources'),expected=row['answer'],answer=answer,exact=answer==row['answer']))
 return output
initial_old=sum(exact(protected));initial_pairs=pair_score();assert all(exact(original_new))
failed=[];safe=(copy.deepcopy(source.state_dict()),copy.deepcopy(decoder.state_dict()));best_pairs=initial_pairs;best_old=initial_old;selected=0;steps=0;history=[];started=time.monotonic()
print(json.dumps(dict(phase='initial',old=initial_old,old_total=83,complete_pairs=initial_pairs,pair_total=8)),flush=True)
for step in range(1,25):
 if time.monotonic()-started>600:break
 optimizer.zero_grad(set_to_none=True);a,b=pairs[(step-1)%len(pairs)];total=0.
 for correct,wrong in ((a,b),(b,a)):
  correct_nll=nll(correct);wrong_nll=nll(dict(correct,answer=wrong['answer']))
  value=.1*correct_nll+.1*F.softplus(.5+correct_nll-wrong_nll);total+=float(value.detach());value.backward()
 value=.1*nll(unclear[(step-1)%len(unclear)]);total+=float(value.detach());value.backward()
 indices=[failed[(step-1)%len(failed)] if failed else (step-1)%56,56+(step-1)%27]
 for i in indices:
  value=.25*nll(protected[i]);total+=float(value.detach());value.backward()
 torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True);optimizer.step();guard.verify();steps=step
 if step%4==0:print(json.dumps(dict(phase='learning',step=step,loss=total)),flush=True)
 if step%8:continue
 old_hits=exact(protected);failed=[i for i,v in enumerate(old_hits) if not v];new_hits=exact(original_new);score=pair_score()
 row=dict(step=step,old=sum(old_hits),old_total=83,new=sum(new_hits),new_total=4,complete_pairs=score,pair_total=8,seconds=round(time.monotonic()-started,1));history.append(row);print(json.dumps(row),flush=True)
 (R/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8')
 if all(new_hits) and sum(old_hits)>=initial_old and (score>best_pairs or score==best_pairs and sum(old_hits)>best_old):
  safe=(copy.deepcopy(source.state_dict()),copy.deepcopy(decoder.state_dict()));best_pairs=score;best_old=sum(old_hits);selected=step
 if sum(old_hits)<50:break
source.load_state_dict(safe[0]);decoder.load_state_dict(safe[1]);guard.verify()
for key,value in frozen_head.items():assert torch.equal(value,decoder.state_dict()[key].detach().cpu()),key
answers=generate(original_new);transfer=generate(held);retained=sum(exact(protected));score=pair_score()
cp={**base,'encoder_checkpoint':{**base['encoder_checkpoint'],'weights':{k:v.detach().cpu().clone() for k,v in source.state_dict().items()}},'generator_weights':{k:v.detach().cpu().clone() for k,v in decoder.state_dict().items()},'parent_checkpoint_sha256':parent['sha256']}
target=R/'candidate.pt';torch.save(cp,target)
result=dict(parent_sha256=parent['sha256'],steps=steps,selected_step=selected,old_before=initial_old,old_after=retained,old_total=83,pairs_before=initial_pairs,pairs_after=score,pair_total=8,new_after=sum(r['exact'] for r in answers),new_total=4,fresh_exact=sum(r['exact'] for r in transfer),fresh_total=len(held),answers=answers,fresh_answers=transfer,checkpoint='candidate.pt',sha256=hashlib.sha256(target.read_bytes()).hexdigest(),frozen_logic_unchanged=guard.verify(),production_changed=False,qualifies_for_deployment=retained==83 and score==8 and all(r['exact'] for r in answers) and all(r['exact'] for r in transfer))
(R/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False),flush=True)
'''
(W/'train_pairwise_meaning_20261025.py').write_text(script,encoding='utf-8')
print('Prepared paired-meaning training, balanced source alternatives, explicit uncertainty and protected old-answer replay.')
