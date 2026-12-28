"""Replace autoregressive decoder experimentally; train QRC/ESN token readouts."""
import copy,hashlib,json,math,random,time,torch
from pathlib import Path
from torch.nn import functional as F
from entry_memory_runtime import restore_entry_runtime
from quantum_dialogue_generator import Reservoirs,TokenReadout,ReservoirGenerator,encoder_condition
from conversation_frame_reader import ConversationFrameReader
from unified_conversation import fresh_state,update_state
from adaptive_conversation_context import build_prompt
from unified_dialogue_curriculum import generator_data

W=Path(__file__).resolve().parent;R=W/'quantum-generator-training-20261026-v1';R.mkdir(exist_ok=True)
assert not (R/'protocol.json').exists(),'Preserve old experiment'
torch.set_num_threads(2);torch.manual_seed(261029);rng=random.Random(261029)
manifest=json.loads((W/'MODEL_FOR_SOURCE_TESTS.json').read_text(encoding='utf-8'));path=W/manifest['checkpoint'];sha=hashlib.sha256(path.read_bytes()).hexdigest();assert sha==manifest['sha256']
runtime,guard=restore_entry_runtime(torch.load(path,map_location='cpu',weights_only=True));source=runtime.encoders.eval().requires_grad_(False);source.coupling_enabled=False;tok=runtime.tokenizer
reader=ConversationFrameReader(W/'language-foundation-20261024-v1/turn-role-alignment-2/reader.pt')
dialogue_protocol=json.loads((W/'free-dialogue-quantum-20261026-v1/protocol.json').read_text(encoding='utf-8'));scenarios=dialogue_protocol['scenarios'];test_user_texts={t for s in scenarios for t in s['turns']}
rows=[];excluded=[];seen=set()
base=json.loads((W/'open-dialogue-2026-10-21/curated.json').read_text(encoding='utf-8'))['train'];extra=json.loads((W/'dialogue-generalization-data-20261022.json').read_text(encoding='utf-8'))['train']
social=[r for r in generator_data(tok)['train'] if r.get('teaching_goal') not in ('ask_now','ask_before','state_set','state_change','state_shift','no_change','recall')]
for origin,examples in [('old_open_dialogue_train',base),('old_authored_train',extra),('old_social_train',social)]:
 for i,row in enumerate(examples):
  text=row['prompt'];answer=row['answer'];decision=reader.read(text);goal=decision['goal'] if decision.get('accepted') else 'other'
  if text.startswith('Rozmowa TSI.'):prompt=text
  else:
   try:prompt=build_prompt(fresh_state(),text,goal,tok,role_tokens=False)[0]
   except ValueError:excluded.append(dict(origin=origin,index=i,reason='whole_prompt_over_budget'));continue
  if text in test_user_texts:excluded.append(dict(origin=origin,index=i,reason='exact_test_input'));continue
  if len(tok.encode(prompt).ids)>220 or len(tok.encode(answer).ids)>96:excluded.append(dict(origin=origin,index=i,reason='whole_example_over_budget'));continue
  if (prompt,answer) in seen:continue
  seen.add((prompt,answer));group=row.get('tree_id') or 'answer:'+answer
  rows.append(dict(prompt=prompt,answer=answer,group=group,origin=origin,index=i))
keys=sorted({r['group'] for r in rows});rng.shuffle(keys);dev_groups=set(keys[:max(3,len(keys)//5)]);train=[r for r in rows if r['group'] not in dev_groups];dev=[r for r in rows if r['group'] in dev_groups]
assert len(train)>=30 and len(dev)>=5 and not {r['group'] for r in train}&{r['group'] for r in dev}
protocol=dict(parent_sha256=sha,source_encoders_frozen=True,old_transformer_decoder_used_for_token_prediction=False,token_embeddings='Frozen own TSI token lookup only; no old decoder blocks or output logits',qubits=8,quantum_state_amplitudes=256,reservoir_features=271,readout_width=512,train_rows=len(train),development_rows=len(dev),development_split_by_conversation_or_answer_group=True,train_next_token_only_on_answer_positions=True,test_dialogue_not_used_for_training_or_selection=True,readout_training_steps=400,max_new_tokens=96,original_language_model_weights_unchanged=True,production_changed=False)
(R/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8');(R/'data.json').write_text(json.dumps(dict(train=train,dev=dev,excluded=excluded),ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(dict(phase='prepared',**protocol)),flush=True)
conditions=[]
with torch.no_grad():
 for i,row in enumerate(train+dev):
  conditions.append(encoder_condition(source,row['prompt']).double())
  if (i+1)%12==0:print(json.dumps(dict(phase='frozen_encoder_conditions',done=i+1,total=len(rows))),flush=True)
C=torch.stack(conditions);cm=C[:len(train)].mean(0);cs=C[:len(train)].std(0,unbiased=False).clamp_min(1e-3);normal=(C-cm)/cs;_,_,vh=torch.linalg.svd(normal[:len(train)],full_matrices=False);cpca=vh[:16];small=normal@cpca.T;csm=small[:len(train)].mean(0);css=small[:len(train)].std(0,unbiased=False).clamp_min(1e-3)
embedding=runtime.decoder.embedding.weight.detach().double();em=embedding.mean(0);es=embedding.std(0,unbiased=False).clamp_min(1e-3);ev=(embedding-em)/es;_,_,evh=torch.linalg.svd(ev,full_matrices=False);encoded=ev@evh[:16].T;encoded=encoded/encoded.std(0,unbiased=False).clamp_min(1e-3);angles=math.pi*torch.tanh(encoded/2)
g=torch.Generator().manual_seed(17);phases=(torch.rand(8,2,generator=g,dtype=torch.float64)-.5)*2*math.pi
g=torch.Generator().manual_seed(43);input_weight=torch.randn(16,271,generator=g,dtype=torch.float64)/4;orthogonal,_=torch.linalg.qr(torch.randn(271,271,generator=g,dtype=torch.float64))
bundle=dict(format='tsi_reservoir_token_generator_v1',parent_checkpoint_sha256=sha,qubits=8,readout_width=512,condition_mean=cm,condition_scale=cs,condition_pca=cpca,condition_small_mean=csm,condition_small_scale=css,token_angles=angles,phases=phases,classical_input=input_weight,classical_recurrent=.9*orthogonal,tokenizer_json=tok.to_str(),readouts={})
reservoir=Reservoirs(bundle);checks=reservoir.verify();print(json.dumps(dict(phase='quantum_checks',**checks)),flush=True)
features={'quantum':[],'classical':[]};targets=[];split_mask=[]
with torch.no_grad():
 for i,(row,condition) in enumerate(zip(train+dev,C)):
  prefix=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(row['prompt']).ids+[tok.token_to_id('[ASSISTANT]')]
  gold=tok.encode(row['answer']).ids+[tok.token_to_id('[EOS]')]
  for kind in ('quantum','classical'):
   state=reservoir.prefix(condition,prefix,kind)
   for token in gold:
    features[kind].append(reservoir.observe(state,kind));state=reservoir.step(state,token,kind)
  targets.extend(gold);split_mask.extend([i<len(train)]*len(gold))
  if (i+1)%8==0:print(json.dumps(dict(phase='token_reservoir_features',done=i+1,total=len(train)+len(dev),tokens=len(targets))),flush=True)
y=torch.tensor(targets);mask=torch.tensor(split_mask);features={k:torch.stack(v) for k,v in features.items()};torch.save(dict(features=features,targets=y,training_mask=mask),R/'token-features.pt')
print(json.dumps(dict(phase='feature_cache_ready',train_tokens=int(mask.sum()),dev_tokens=int((~mask).sum()))),flush=True)
training_indices=torch.where(mask)[0];dev_indices=torch.where(~mask)[0];gen=torch.Generator().manual_seed(261029);batches=[training_indices[torch.randint(len(training_indices),(128,),generator=gen)] for _ in range(400)];history={}
for kind in ('classical','quantum'):
 torch.manual_seed(261029);model=TokenReadout(271,tok.get_vocab_size(),512);optimizer=torch.optim.AdamW(model.parameters(),lr=.001,weight_decay=.0001)
 X=features[kind];mean=X[mask].mean(0);scale=X[mask].std(0,unbiased=False).clamp_min(.02);X=(X-mean)/scale
 def evaluate():
  model.eval()
  with torch.no_grad():
   z=model(X[~mask]);return dict(nll=float(F.cross_entropy(z,y[~mask])),accuracy=float((z.argmax(-1)==y[~mask]).float().mean()))
 best_loss=float('inf');best=None;best_step=None;records=[];start=time.monotonic()
 for step,indices in enumerate(batches,1):
  model.train();loss=F.cross_entropy(model(X[indices]),y[indices]);optimizer.zero_grad(set_to_none=True);loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.);optimizer.step()
  if step%50:continue
  evaluation=evaluate();record=dict(kind=kind,step=step,train_nll=float(loss.detach()),development=evaluation,seconds=round(time.monotonic()-start,1));records.append(record);print(json.dumps(record),flush=True)
  if evaluation['nll']<best_loss:best_loss=evaluation['nll'];best=copy.deepcopy(model.state_dict());best_step=step
  (R/'training-history.json').write_text(json.dumps({**history,kind:records},indent=2),encoding='utf-8')
 model.load_state_dict(best);history[kind]=records;bundle['readouts'][kind]=dict(weights=best,feature_mean=mean,feature_scale=scale,selected_step=best_step,development=evaluate(),trainable_parameters=sum(p.numel() for p in model.parameters()))
torch.save(bundle,R/'generator.pt');bundle=torch.load(R/'generator.pt',map_location='cpu',weights_only=True)
outputs=[];text=['# Rozmowy po zastąpieniu generatora — 26.10.2026','','Nowe generatory rekurencyjne korzystają z zamrożonych enkoderów TSI. Wariant kwantowy używa ośmiu symulowanych kubitów i uczonego odczytu następnego tokena. Dotychczasowy dekoder transformera nie wybiera tokenów.','']
for kind in ('classical','quantum'):
 generator=ReservoirGenerator(source,tok,bundle,kind);text+=['## '+kind,'']
 generator.answer(build_prompt(fresh_state(),'Cześć.','greeting',tok)[0],max_new_tokens=32)
 for scenario in scenarios:
  state=fresh_state();text+=['### '+scenario['name'],'']
  for index,user_text in enumerate(scenario['turns']):
   decision=reader.read(user_text);state=update_state(state,user_text,decision);goal=decision['goal'] if decision.get('accepted') else 'other';prompt,budget=build_prompt(state,user_text,goal,tok,role_tokens=False)
   answer=generator.answer(prompt,max_new_tokens=96);record=dict(kind=kind,scenario=scenario['name'],turn=index+1,user=user_text,answer=answer['text'],generation=answer,context_budget=budget,prompt=prompt);outputs.append(record);state['turns'].append(dict(user=user_text,assistant=answer['text']))
   text+=['**Ty:** '+user_text,'','**TSI:** '+(answer['text'] or '[pusta odpowiedź]'),'',f'Czas: {answer["ms"]/1000:.3f} s.','']
   (R/'outputs.json').write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf-8');(R/'TRANSCRIPT.md').write_text('\n'.join(text),encoding='utf-8');print(json.dumps(dict(phase='dialogue',kind=kind,scenario=scenario['name'],turn=index+1,answer=answer['text'],seconds=round(answer['ms']/1000,3)),ensure_ascii=False),flush=True)
   assert guard.verify()
summary={}
for kind in ('classical','quantum'):
 rr=[r for r in outputs if r['kind']==kind];times=sorted(r['generation']['ms'] for r in rr)
 summary[kind]=dict(turns=len(rr),median_ms=times[len(times)//2] if len(times)%2 else (times[len(times)//2-1]+times[len(times)//2])/2,mean_ms=sum(times)/len(times),ended_with_eos=sum(r['generation']['ended_with_eos'] for r in rr),truncated=sum(r['generation']['truncated'] for r in rr),empty=sum(not r['answer'].strip() for r in rr),selected_step=bundle['readouts'][kind]['selected_step'],development=bundle['readouts'][kind]['development'])
assert guard.verify() and hashlib.sha256(path.read_bytes()).hexdigest()==sha
result=dict(protocol=protocol,simulator_checks=checks,summary=summary,new_generator_checkpoint='generator.pt',sha256=hashlib.sha256((R/'generator.pt').read_bytes()).hexdigest(),original_transformer_decoder_used_for_generation=False,old_language_model_weights_changed=False,production_changed=False,quality_review_pending=True)
(R/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
