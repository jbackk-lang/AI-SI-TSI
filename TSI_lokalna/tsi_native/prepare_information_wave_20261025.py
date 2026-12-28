from pathlib import Path
W=Path(__file__).resolve().parent
script=(W/'run_capacity_probe_20261025.py').read_text(encoding='utf-8')
script=script.replace("R=W/'capacity-probe-20261025-v1'","R=W/'information-wave-20261025-v1'")
script=script.replace('train=[all_rows[i] for i in (0,4,8,12)]','train=[all_rows[i] for i in (0,1,4,5,8,9,12,13)]')
script=script.replace('max_seconds=300,max_steps=32','max_seconds=240,max_steps=26')
script=script.replace("objective='Diagnostic four-example fit with no old-answer protection; no capacity expansion and no deployment'","objective='Compare 2-3-2-3-3 information blocks with a shuffled identical multiset; diagnostic only, no automatic deployment'")
script=script[:script.index('params=[p for p in source.parameters()')]
script+='''
params=[p for p in source.parameters() if p.requires_grad]+[p for p in decoder.parameters() if p.requires_grad]
origin=(copy.deepcopy(source.state_dict()),copy.deepcopy(decoder.state_dict()))
wave=[]
for cycle in range(2):
 for block,repeats in enumerate((2,3,2,3,3)):
  concept=(cycle*5+block)%4
  wave.extend(concept*2+(j%2) for j in range(repeats))
shuffled=wave[:];random.Random(2523233).shuffle(shuffled)
assert sorted(wave)==sorted(shuffled) and len(wave)==26
def generate(rows):
 output=[]
 for row in rows:
  answer=runtime.answer(row['prompt'],decoder_text=row['decoder_prompt'],max_new_tokens=12)['text']
  output.append(dict(question=row['question'],expected=row['answer'],answer=answer,exact=answer==row['answer']))
 return output
results={}
for label,order in [('wave_23233',wave),('same_information_shuffled',shuffled)]:
 source.load_state_dict(origin[0]);decoder.load_state_dict(origin[1]);torch.manual_seed(2523233)
 optimizer=torch.optim.AdamW([dict(params=[p for p in source.parameters() if p.requires_grad],lr=1e-6),dict(params=[p for p in decoder.parameters() if p.requires_grad],lr=1e-4)],weight_decay=0)
 started=time.monotonic();history=[];completed=[]
 for step,index in enumerate(order,1):
  if time.monotonic()-started>240:break
  optimizer.zero_grad(set_to_none=True);z,gold,_=logits(train[index]);loss=F.cross_entropy(z,gold);loss.backward()
  torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True);optimizer.step();guard.verify();completed.append(index)
  if step%4==0 or step==len(order):
   row=dict(arm=label,step=step,loss=float(loss.detach()),train_exact=sum(exact(train)),train_total=len(train),seconds=round(time.monotonic()-started,1));history.append(row);print(json.dumps(row),flush=True)
   (R/(label+'-history.json')).write_text(json.dumps(history,indent=2),encoding='utf-8')
 trained=generate(train);transfer=generate(held);retained=sum(exact(protected))
 cp={**base,'encoder_checkpoint':{**base['encoder_checkpoint'],'weights':{k:v.detach().cpu().clone() for k,v in source.state_dict().items()}},'generator_weights':{k:v.detach().cpu().clone() for k,v in decoder.state_dict().items()},'parent_checkpoint_sha256':parent['sha256']}
 target=R/(label+'.pt');torch.save(cp,target)
 results[label]=dict(steps=len(completed),order=completed,train_exact=sum(r['exact'] for r in trained),train_total=len(train),held_exact=sum(r['exact'] for r in transfer),held_total=len(held),protected_exact=retained,protected_total=len(protected),answers=trained,held_answers=transfer,checkpoint=target.name,sha256=hashlib.sha256(target.read_bytes()).hexdigest(),seconds=round(time.monotonic()-started,1))
 (R/'partial-results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
del origin
result=dict(parent_sha256=parent['sha256'],equal_information_and_steps=results['wave_23233']['steps']==results['same_information_shuffled']['steps']==26,pattern=[2,3,2,3,3],arms=results,architecture_changed=False,production_changed=False,old_answers_protected=False,physical_resonance_established=False,diagnostic_only=True)
(R/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False),flush=True)
'''
(W/'run_information_wave_20261025.py').write_text(script,encoding='utf-8')
print('Prepared equal-data wave versus shuffled-order comparison; both research checkpoints retained.')
