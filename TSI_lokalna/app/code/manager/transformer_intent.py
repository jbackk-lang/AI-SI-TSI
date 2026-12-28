"""Task adaptation of a local pretrained encoder, with original manager distillation."""
from contextual_study import *
from transformers import AutoTokenizer,AutoModelForSequenceClassification

RUN=HERE/'transformer_intent_artifacts';DEST=OUT/'transformer_intent'

def build_model(spec):
 tokenizer=AutoTokenizer.from_pretrained(spec['path'],local_files_only=True,token=False,trust_remote_code=False)
 model=AutoModelForSequenceClassification.from_pretrained(spec['path'],local_files_only=True,token=False,trust_remote_code=False,use_safetensors=True,num_labels=5,ignore_mismatched_sizes=True)
 model.config.num_labels=5;model.config.id2label={i:s for i,s in enumerate(LABELS)};model.config.label2id={s:i for i,s in enumerate(LABELS)}
 for p in model.parameters():p.requires_grad_(False)
 for p in model.classifier.parameters():p.requires_grad_(True)
 base=model.base_model;prefix=model.base_model_prefix;count=len(base.encoder.layer)
 if getattr(base,'pooler',None) is not None:
  for p in base.pooler.parameters():p.requires_grad_(True)
 prefixes=('classifier.',prefix+'.pooler.',prefix+f'.encoder.layer.{count-2}.',prefix+f'.encoder.layer.{count-1}.')
 names=[n for n,p in model.named_parameters() if n.startswith(prefixes)]
 return tokenizer,model,names

def evaluate_transformer(model,encoded,labels,rows,batch_size=32):
 model.eval();records=[];ce=0
 with torch.no_grad():
  for start in range(0,len(labels),batch_size):
   batch={k:v[start:start+batch_size] for k,v in encoded.items()};limit=int(batch['attention_mask'].sum(-1).max());batch={k:v[:,:limit] for k,v in batch.items()};logits=model(**batch).logits;y=labels[start:start+batch_size]
   ce+=float(nn.functional.cross_entropy(logits,y,reduction='sum'))
   for r,p in zip(rows[start:start+batch_size],logits.argmax(-1)):
    records.append(dict(text=r['text'],expected=LABELS[r['label']],predicted=LABELS[int(p)],correct=int(p)==r['label']))
 return dict(correct=sum(r['correct'] for r in records),n=len(records),ce=ce/len(records),rows=records)

def main(encoder_spec_file=None,defer_final=False,seed=15102058):
 torch.set_num_threads(4);torch.manual_seed(seed);random.seed(seed)
 if RUN.exists():raise RuntimeError('Existing transformer task adaptation')
 RUN.mkdir();DEST.mkdir(parents=True)
 previous=json.loads((HERE/'contextual_artifacts/protocol.json').read_text(encoding='utf-8'))
 train=previous['train'];dev=previous['dev'];final=previous['final'];old=json.loads((ART/'fixtures.json').read_text(encoding='utf-8'));spec=json.loads(Path(encoder_spec_file).read_text(encoding='utf-8')) if encoder_spec_file else previous['encoder']
 tokenizer,model,names=build_model(spec)
 texts={name:[r['text'] for r in rows] for name,rows in [('train',train),('dev',dev),('old_dev',old['dev'])]}
 encoded={name:tokenizer(t,padding=True,truncation=True,max_length=192,return_tensors='pt') for name,t in texts.items()}
 labels={name:torch.tensor([r['label'] for r in rows]) for name,rows in [('train',train),('dev',dev),('old_dev',old['dev'])]}
 features=torch.load(HERE/'contextual_artifacts/features.pt',weights_only=True)
 parent={name:features[name]['parent'] for name in features}
 assert len(parent['train'])==len(train)
 source_dev=parent['dev'].argmax(-1)==labels['dev']
 natural=torch.tensor([r['weight']>1 for r in train]);source_train=parent['train'].argmax(-1)==labels['train']
 rng=random.Random(seed);groups=[[i for i,r in enumerate(train) if r['label']==i_label] for i_label in range(5)];schedule=[]
 for epoch in range(6):
  order=[];size=max(map(len,groups))
  for group in groups:order+=group+rng.choices(group,k=size-len(group))
  rng.shuffle(order);assert set(order)==set(range(len(train)))
  for start in range(0,len(order),16):schedule.append(order[start:start+16])
 save_json(RUN/'protocol.json',dict(train=train,dev=dev,final=final,schedule=schedule,encoder=spec,starting_active=previous['starting_active'],seed=seed,architecture='External pretrained encoder: embeddings and lower layers frozen. Classifier/pooler adapted first100 steps; last2 layers then trained at low lr. Frozen lower-layer dropout kept off. Current TSI manager supplies distillation only.',head_lr='Warmup1e-3 then2e-4; encoder last2 layers2e-5 with decay; frozen lower layers eval; dynamically trimmed padding.',selection='DEV>=90%, zero parent-correct DEV losses, old DEV240/240, zero source-correct natural TRAIN losses. Check50; stop10pp DEV or old DEV drop from peak. Final80 closed until gate met.',acceptance='Final>=90%, no parent-correct final losses, old retention no loss, full execution>=90%.',source=spec['source'],scope='Language foundation is external pretraining, not autonomous TSI learning from scratch. Synthetic bounded task.'))
 base_model=model.base_model
 head=list(model.classifier.parameters())+(list(base_model.pooler.parameters()) if getattr(base_model,'pooler',None) is not None else [])
 top=list(base_model.encoder.layer[-2:].parameters())
 optimizer=torch.optim.AdamW([{'params':head,'lr':.0002},{'params':top,'lr':0}],weight_decay=.01)
 initial=evaluate_transformer(model,encoded['dev'],labels['dev'],dev);initial_old=evaluate_transformer(model,encoded['old_dev'],labels['old_dev'],old['dev'])
 peaks=[initial['correct']/initial['n'],initial_old['correct']/initial_old['n']];best=None;selected=0;key=(-1,float('-inf'));history=[];reason='budget_completed'
 weights=torch.tensor([r['weight'] for r in train])
 for step,indices in enumerate(schedule,1):
  if step==101:
   for p in top:p.requires_grad_(True)
  optimizer.param_groups[0]['lr']=(.001 if step<=100 else .0002)*(.25+.75*(1-step/len(schedule)))
  optimizer.param_groups[1]['lr']=0 if step<=100 else .00002*(.25+.75*(1-(step-100)/max(1,len(schedule)-100)))
  idx=torch.tensor(indices);batch={k:v[idx] for k,v in encoded['train'].items()};limit=int(batch['attention_mask'].sum(-1).max());batch={k:v[:,:limit] for k,v in batch.items()}
  model.eval();model.classifier.train()
  if getattr(base_model,'pooler',None) is not None:base_model.pooler.train()
  if hasattr(model,'dropout'):model.dropout.train()
  if step>100:
   for layer in base_model.encoder.layer[-2:]:layer.train()
  logits=model(**batch).logits;y=labels['train'][idx]
  loss=(nn.functional.cross_entropy(logits,y,reduction='none')*weights[idx]).mean()
  mask=source_train[idx]
  if mask.any():loss+=.2*nn.functional.kl_div((logits[mask]/2).log_softmax(-1),(parent['train'][idx][mask]/2).softmax(-1),reduction='batchmean')*4
  assert torch.isfinite(loss);optimizer.zero_grad();loss.backward();nn.utils.clip_grad_norm_(head+top,1);optimizer.step()
  if step%50 and step!=len(schedule):continue
  d=evaluate_transformer(model,encoded['dev'],labels['dev'],dev);o=evaluate_transformer(model,encoded['old_dev'],labels['old_dev'],old['dev'])
  natural_indices=natural.nonzero().flatten();n_rows=[train[i] for i in natural_indices.tolist()]
  n=evaluate_transformer(model,{k:v[natural_indices] for k,v in encoded['train'].items()},labels['train'][natural_indices],n_rows)
  lost=sum(bool(pc) and not r['correct'] for pc,r in zip(source_dev,d['rows']));natural_lost=sum(bool(pc) and not r['correct'] for pc,r in zip(source_train[natural_indices],n['rows']))
  rates=[d['correct']/d['n'],o['correct']/o['n']];drop=any(a-b>=.1-1e-9 for a,b in zip(peaks,rates));candidate=(d['correct'],-d['ce'])
  if not drop and lost==0 and natural_lost==0 and o['correct']==o['n'] and candidate>key:
   key=candidate;selected=step;best={n:p.detach().clone() for n,p in model.named_parameters() if n in names}
   torch.save(dict(delta=best,encoder=spec,kind='PretrainedIntent',selected=selected,source_manager=previous['starting_active']),RUN/'best.pt')
  history.append(dict(step=step,stage='classifier' if step<=100 else 'top2_layers',dev=d['correct'],dev_n=d['n'],dev_lost=lost,old=o['correct'],natural_lost=natural_lost,selected=selected))
  print(json.dumps(history[-1]),flush=True);save_json(DEST/'progress.json',dict(status='running',history=history))
  torch.save(dict(delta={n:p.detach() for n,p in model.named_parameters() if n in names},optimizer=optimizer.state_dict(),next_schedule_index=step,history=history,torch_rng=torch.get_rng_state(),python_rng=random.getstate()),RUN/'latest.pt')
  if drop:reason='monitor_drop_10pp';break
  peaks=[max(a,b) for a,b in zip(peaks,rates)]
 if best is None or key[0]/len(dev)<.90:
  save_json(DEST/'report.json',dict(status='development_gate_not_met',selected=selected,updates=step,history=history,final_opened=False,activated=False));return
 if defer_final:
  save_json(DEST/'report.json',dict(status='development_gate_met_final_deferred',selected=selected,updates=step,history=history,dev_correct=key[0],dev_n=len(dev),final_opened=False,activated=False));return
 model.load_state_dict(best,strict=False);model.eval()
 from runtime import ExperimentalManager
 parent_manager=ExperimentalManager();torch.set_num_threads(4);tests={}
 for name,rows in [('fresh_final',final),('old_retention',old['combinations'])]:
  inputs=tokenizer([r['text'] for r in rows],padding=True,truncation=True,max_length=192,return_tensors='pt');y=torch.tensor([r['label'] for r in rows])
  result=evaluate_transformer(model,inputs,y,rows);baseline=measure_direct(parent_manager.model,rows)
  tests[name]=dict(before=baseline['correct'],after=result['correct'],n=result['n'],lost=sum(a['correct'] and not b['correct'] for a,b in zip(baseline['rows'],result['rows'])),rows=[dict(**b,parent_correct=a['correct']) for a,b in zip(baseline['rows'],result['rows'])])
 save_json(DEST/'report.json',dict(status='completed',selected=selected,updates=step,history=history,tests=tests,encoder=spec,activated=False))
 (DEST/'WYNIKI.md').write_text('# Dostrojenie górnych warstw enkodera językowego\n\n'+'\n'.join(f"- {n}: {t['before']} → {t['after']}/{t['n']}, utracone {t['lost']}." for n,t in tests.items())+'\n\nWcześniejsza wiedza językowa pochodzi z publicznego modelu MiniLM, nie z TSI uczonej od zera. Trening i wnioskowanie są lokalne. Dolne4 warstwy i embeddingi pozostają zamrożone. Test80 odłożono przed uczeniem i otwarto dopiero po przejściu bramki DEV. Syntetyczny ograniczony zakres, nie dowód uniwersalności.\n',encoding='utf-8')
 save_json(DEST/'progress.json',dict(status='completed',selected=selected));print(json.dumps(dict(selected=selected,tests={n:[t['before'],t['after'],t['n'],t['lost']] for n,t in tests.items()})),flush=True)

if __name__=='__main__':main()
