from pathlib import Path
W=Path(__file__).resolve().parent
script=(W/'train_definition_curriculum_20261025.py').read_text(encoding='utf-8')
script=script.replace("R=W/'definition-curriculum-20261025-v1'","R=W/'capacity-probe-20261025-v1'")
anchor='protocol=dict('
at=script.index(anchor)
script=script[:at]+"all_rows=train;held=[all_rows[i] for i in (2,6,10,14)];train=[all_rows[i] for i in (0,4,8,12)];monitor=train\n"+script[at:]
script=script.replace('protected_n=len(protected)','protected_n=0').replace('old_status_controls_used_as_rehearsal=True','old_status_controls_used_as_rehearsal=False')
script=script.replace('max_seconds=600,max_steps=48','max_seconds=300,max_steps=32')
script=script.replace("objective='Repeated short source-category extraction, distractors, unknowns and targeted recovery of previous answers'","objective='Diagnostic four-example fit with no old-answer protection; no capacity expansion and no deployment'")
script=script[:script.index('teachers={}')]
script+='''
params=[p for p in source.parameters() if p.requires_grad]+[p for p in decoder.parameters() if p.requires_grad]
optimizer=torch.optim.AdamW([dict(params=[p for p in source.parameters() if p.requires_grad],lr=1e-6),dict(params=[p for p in decoder.parameters() if p.requires_grad],lr=1e-4)],weight_decay=0)
def generate(rows):
 output=[]
 for row in rows:
  result=runtime.answer(row['prompt'],decoder_text=row['decoder_prompt'],max_new_tokens=12)
  output.append(dict(question=row['question'],expected=row['answer'],answer=result['text'],exact=result['text']==row['answer']))
 return output
before=generate(train);history=[];started=time.monotonic();steps=0
for step in range(1,33):
 if time.monotonic()-started>300:break
 optimizer.zero_grad(set_to_none=True);total=0.
 for row in train:
  z,gold,weights=logits(row);value=F.cross_entropy(z,gold)/len(train);total+=float(value.detach());value.backward()
 torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True);optimizer.step();guard.verify();steps=step
 if step%4:continue
 hits=exact(train);record=dict(step=step,loss=total,train_exact=sum(hits),total=4,seconds=round(time.monotonic()-started,1));history.append(record)
 (R/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8');print(json.dumps(record),flush=True)
 if all(hits):break
after=generate(train);transfer=generate(held)
result=dict(parent_sha256=parent['sha256'],architecture_changed=False,old_answers_protected=False,production_changed=False,steps=steps,parameters=sum(p.numel() for p in source.parameters())+sum(p.numel() for p in decoder.parameters()),decoder_config=decoder.config,before_exact=sum(r['exact'] for r in before),after_exact=sum(r['exact'] for r in after),train_total=4,transfer_exact=sum(r['exact'] for r in transfer),transfer_total=4,before=before,after=after,transfer=transfer,frozen_logic_unchanged=guard.verify(),diagnostic_only=True)
(R/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False),flush=True)
'''
(W/'run_capacity_probe_20261025.py').write_text(script,encoding='utf-8')
print('Prepared isolated four-example capacity probe; no original-answer constraints or live weight changes.')
