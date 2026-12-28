from pathlib import Path
W=Path(__file__).resolve().parent
script=(W/'train_source_contrast_20261025.py').read_text(encoding='utf-8')
script=script.replace("R=W/'source-contrast-20261025-v1'","R=W/'source-consolidation-20261025-v1'")
old="P=W/'source-readout-rehearsal-20261025';parent=json.loads((P/'result.json').read_text());path=P/parent['checkpoint'];assert hashlib.sha256(path.read_bytes()).hexdigest()==parent['sha256']"
new="P=W/'source-contrast-20261025-v1';parent=json.loads((P/'result.json').read_text(encoding='utf-8'));path=P/parent['checkpoint'];parent['sha256']=hashlib.sha256(path.read_bytes()).hexdigest()"
assert old in script;script=script.replace(old,new)
script=script.replace('for head in (decoder.status_hidden,decoder.status_output,decoder.truth_projection):head.requires_grad_(False)','decoder.truth_projection.requires_grad_(False)')
script=script.replace("n.startswith(('status_hidden.','status_output.','truth_projection.'))","n.startswith('truth_projection.')")
at=script.index('protocol=dict(')
augment='''original_new=train[:];prior_held=held[:]
for prefix in ('Opis: ','Znaczenie w tym zdaniu: '):
 for sentence,answer in ((meaning_a,'Budowla.'),(meaning_b,'Mechanizm.')):
  for q in ('Podaj znaczenie słowa zamek.','Co oznacza tutaj zamek?'):train.append(form([prefix+sentence],q,answer))
held=[]
for sense,answer in (('budowla','Budowla.'),('mechanizm','Mechanizm.')):
 held.extend([form([f'W tej rozmowie słowo zamek oznacza {sense}.'],question,answer),form([f'Zamek oznacza tu {sense}.'],'Wyjaśnij słowo zamek.',answer),form([f'Flep to {sense}.'],'Co oznacza flep?',answer)])
held.extend([form([],'Podaj znaczenie słowa flep.',clarify),form(['Flep to budowla.','Flep to mechanizm.'],'Co oznacza flep?',clarify)])
for sentence,answer in ((meaning_a,'Budowla.'),(meaning_b,'Mechanizm.')):
 for reverse in (False,True):
  sources=[sentence,'Rower to pojazd.'];held.append(form(list(reversed(sources)) if reverse else sources,question,answer))
assert len(train)==12 and len(held)==12
'''
script=script[:at]+augment+script[at:]
script=script.replace('protected_n=0','protected_n=len(protected)').replace('max_seconds=420,max_steps=32','max_seconds=480,max_steps=16')
script=script.replace("trainable='Both encoders including H512 and decoder; schema matrices and existing F/U readout frozen'","trainable='Both encoders, H512, decoder and learned F/U readout; compiled schema and truth projection frozen'")
script=script.replace("objective='Same question, different source: two senses, missing source and ambiguity; balanced joint fitting and independent paraphrase/novel-word evaluation'","objective='Preserve four source contrasts while restoring old answers; jointly recalibrate learned readout, augment paraphrases, evaluate fresh sources'")
script=script.replace('old_status_controls_used_as_rehearsal=False','old_status_controls_used_as_rehearsal=True')
script=script[:script.index('params=[p for p in source.parameters()')]
script+='''
encparams=[p for p in source.parameters() if p.requires_grad]
heads=[p for module in (decoder.status_hidden,decoder.status_output) for p in module.parameters() if p.requires_grad]
head_ids={id(p) for p in heads};decparams=[p for p in decoder.parameters() if p.requires_grad and id(p) not in head_ids];params=encparams+decparams+heads
optimizer=torch.optim.AdamW([dict(params=encparams,lr=1e-7),dict(params=decparams,lr=1e-5),dict(params=heads,lr=2e-5)],weight_decay=0)
def generate(rows):
 output=[]
 for row in rows:
  extra={};word=row.get('word')
  if word is not None:extra['readout_word' if row.get('withheld') else 'memory_word']=word
  result=runtime.answer(row['prompt'],decoder_text=row['decoder_prompt'],max_new_tokens=32,**extra)
  output.append(dict(question=row.get('question'),expected=row['answer'],answer=result['text'],exact=result['text']==row['answer']))
 return output
def loss(row):
 z,gold,_=logits(row);return F.cross_entropy(z,gold)
old_hits=exact(protected);initial_old=sum(old_hits);initial_new=sum(exact(original_new));assert initial_new==4
failed=[i for i,v in enumerate(old_hits) if not v]
safe=(copy.deepcopy(source.state_dict()),copy.deepcopy(decoder.state_dict()));best_old=initial_old;selected=0;history=[];started=time.monotonic();steps=0
print(json.dumps(dict(phase='initial',old=initial_old,old_total=83,new=initial_new,new_total=4)),flush=True)
for step in range(1,17):
 if time.monotonic()-started>480:break
 optimizer.zero_grad(set_to_none=True);total=0.
 new_rows=[original_new[(step-1)%4],train[4+(step-1)%8]]
 old_indices=[failed[(step-1)%len(failed)] if failed else (step-1)%48,56+(step-1)%27,48+(step-1)%8 if step%2==0 else (step-1)%48]
 for row in new_rows:
  value=loss(row)/4;total+=float(value.detach());value.backward()
 for i in old_indices:
  value=loss(protected[i])/6;total+=float(value.detach());value.backward()
 torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True);optimizer.step();guard.verify();steps=step
 if step%4:continue
 old_hits=exact(protected);failed=[i for i,v in enumerate(old_hits) if not v];new_hits=exact(original_new)
 record=dict(step=step,loss=total,old=sum(old_hits),old_total=83,new=sum(new_hits),new_total=4,failed_indices=failed,seconds=round(time.monotonic()-started,1));history.append(record);print(json.dumps(record),flush=True)
 (R/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8')
 if all(new_hits) and sum(old_hits)>best_old:
  safe=(copy.deepcopy(source.state_dict()),copy.deepcopy(decoder.state_dict()));best_old=sum(old_hits);selected=step
 if sum(old_hits)<42:break
 if all(old_hits) and all(new_hits):break
source.load_state_dict(safe[0]);decoder.load_state_dict(safe[1]);guard.verify()
for key,value in frozen_head.items():assert torch.equal(value,decoder.state_dict()[key].detach().cpu()),key
answers=generate(original_new);transfer=generate(held);retained=sum(exact(protected))
cp={**base,'encoder_checkpoint':{**base['encoder_checkpoint'],'weights':{k:v.detach().cpu().clone() for k,v in source.state_dict().items()}},'generator_weights':{k:v.detach().cpu().clone() for k,v in decoder.state_dict().items()},'parent_checkpoint_sha256':parent['sha256']}
target=R/'candidate.pt';torch.save(cp,target)
result=dict(parent_sha256=parent['sha256'],steps=steps,selected_step=selected,new_before=initial_new,new_after=sum(r['exact'] for r in answers),new_total=4,old_before=initial_old,old_after=retained,old_total=83,fresh_exact=sum(r['exact'] for r in transfer),fresh_total=len(held),answers=answers,fresh_answers=transfer,checkpoint='candidate.pt',sha256=hashlib.sha256(target.read_bytes()).hexdigest(),frozen_logic_unchanged=guard.verify(),learned_readout_trainable=True,production_changed=False,qualifies_for_deployment=retained==83 and all(r['exact'] for r in answers) and all(r['exact'] for r in transfer))
(R/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False),flush=True)
'''
(W/'train_source_consolidation_20261025.py').write_text(script,encoding='utf-8')
print('Prepared consolidation: new source contrasts retained, targeted old-answer replay, learned readout recalibrated while formal rules stay frozen.')
