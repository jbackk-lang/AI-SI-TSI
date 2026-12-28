"""Local frozen pretrained sentence vectors + learned TSI intent readout."""
from full_coverage import *
from pretrained_semantics import LanguageVectors
from contextual_final import final_cases

RUN=HERE/'contextual_artifacts';DEST=OUT/'contextual'

class VectorReadout(nn.Module):
 def __init__(self,mean,std,temperature=1):
  super().__init__();self.register_buffer('mean',mean);self.register_buffer('std',std);self.temperature=temperature
  self.correction=nn.Sequential(nn.Linear(len(mean)+5,64),nn.Tanh(),nn.Dropout(.1),nn.Linear(64,5))
  nn.init.zeros_(self.correction[-1].weight);nn.init.zeros_(self.correction[-1].bias)
 def forward(self,features,parent):
  normalized=(features-self.mean)/self.std
  signal=parent if self.temperature else torch.zeros_like(parent)
  return signal/(self.temperature or 1)+self.correction(torch.cat([normalized,signal/8],-1))

def main(encoder_spec_file=None,temperatures=(1,4)):
 torch.set_num_threads(4);torch.manual_seed(15102057);random.seed(15102057)
 if RUN.exists():raise RuntimeError('Existing contextual experiment')
 RUN.mkdir();DEST.mkdir(parents=True)
 from runtime import ExperimentalManager
 manager=ExperimentalManager();torch.set_num_threads(4)
 assert manager.model_kind=='direct_neural'
 active=json.loads((HERE/'active_manager.json').read_text(encoding='utf-8'))
 old=json.loads((ART/'fixtures.json').read_text(encoding='utf-8'))
 prior=json.loads((HERE/'experience_artifacts/protocol.json').read_text(encoding='utf-8'))
 human_prior=json.loads((HERE/'human_replay_artifacts/protocol.json').read_text(encoding='utf-8'))
 dev=prior['final'];final=final_cases();natural=human_prior['human_train']+prior['dev']+human_prior['dev']
 pool=prior['base'];rng=random.Random(15102057)
 generated=sum([rng.sample([r for r in pool if r['label']==y],60) for y in range(5)],[])
 generated+=rng.sample(prior['focus'],120)+rng.sample(prior['mixed'],120)
 questions=[]
 for body,label in [('rozwiązać równanie bez wykresu',0),('obliczyć pierwiastki i narysować wykres',1),('narysować sam wykres funkcji',2),('pomóc mi określić rodzaj zadania',3),('przesłać rozwiązania pocztą elektroniczną',4)]:
  for template in ['mógłbyś proszę {x}','potrafisz dla mnie {x}','proszę czy mógłbyś {x}']:
   questions.append(dict(text=template.format(x=body),label=label))
 exclude={r['text'] for r in dev+final+old['dev']+old['combinations']}
 assert not {r['text'] for r in final}&{r['text'] for r in natural+generated+questions+old['train']+dev}
 unique={}
 for r in old['train']+generated+natural+questions:
  if r['text'] in exclude:continue
  row=dict(text=r['text'],label=r['label'],weight=3.0 if r in natural+questions else 1.0)
  if row['text'] in unique:assert unique[row['text']]['label']==row['label'],'Contradictory label'
  unique[row['text']]=row
 train=list(unique.values())
 encoder_spec_file=encoder_spec_file or HERE/'pretrained_language.json'
 save_json(RUN/'protocol.json',dict(train=train,dev=dev,final=final,old_dev=old['dev'],old_retention=old['combinations'],starting_active=active,encoder=json.loads(Path(encoder_spec_file).read_text(encoding='utf-8')),seed=15102057,temperatures=list(temperatures),steps=1000,selection='DEV60 correct then CE with zero parent-correct DEV losses, zero old DEV losses and zero source-correct natural TRAIN losses. Gate final80 until DEV>=90%. Final80 only once after all configurations selected.',architecture='Frozen external contextual sentence vectors (CLS+masked mean); frozen current TSI neural manager logits; learned residual readout. Local inference, no remote data upload, no lexical rules or label lookup at inference.',provenance='External language pretraining is NOT learned by TSI from scratch. Original encoder answers are not used as labels.',scope='Synthetic assistant-authored bounded five-intent task, no authentic-user or universal language claim. Prior disclosed tests are explicitly TRAIN/DEV; final80 novel literal inputs with varied constructions, including questions and plan changes. Some broader construction families may be known historically.'))
 encoder=LanguageVectors();tables={}
 for name,rows in [('train',train),('dev',dev),('old_dev',old['dev'])]:
  parts=[];parents=[]
  for start in range(0,len(rows),64):
   texts=[r['text'] for r in rows[start:start+64]]
   parts.append(encoder.contextual(texts))
   with torch.no_grad():parents.append(manager.model.run(texts)[0])
   print(json.dumps(dict(status='extracting_frozen_context_vectors',split=name,done=min(start+64,len(rows)),n=len(rows))),flush=True)
   save_json(DEST/'progress.json',dict(status='extracting',split=name,done=min(start+64,len(rows)),n=len(rows)))
  tables[name]=dict(x=torch.cat(parts),parent=torch.cat(parents),y=torch.tensor([r['label'] for r in rows]))
 torch.save(tables,RUN/'features.pt')
 mean=tables['train']['x'].mean(0);std=tables['train']['x'].std(0).clamp_min(.01)
 natural_mask=torch.tensor([r['weight']>1 for r in train]);weights=torch.tensor([r['weight'] for r in train])
 parent_dev=tables['dev']['parent'].argmax(-1)==tables['dev']['y'];parent_natural=tables['train']['parent'].argmax(-1)==tables['train']['y']
 def evaluate_head(model,split):
  model.eval();t=tables[split]
  with torch.no_grad():logits=model(t['x'],t['parent']);correct=logits.argmax(-1)==t['y'];ce=float(nn.functional.cross_entropy(logits,t['y']))
  return correct,ce
 common=VectorReadout(mean,std);shared=copy.deepcopy(common.state_dict());results={};best_model=None;best_overall=None;best_temperature=None
 rng=random.Random(15102057);groups=[[i for i,r in enumerate(train) if r['label']==y] for y in range(5)]
 batches=[sum([rng.choices(g,k=24) for g in groups],[]) for _ in range(1000)]
 save_json(RUN/'batches.json',batches)
 for temperature in temperatures:
  model=VectorReadout(mean,std,temperature);model.load_state_dict(shared)
  optimizer=torch.optim.AdamW(model.parameters(),lr=.003,weight_decay=.03)
  correct,ce=evaluate_head(model,'dev');key=(int(correct.sum()),-ce);best=copy.deepcopy(model.state_dict());selected=0;history=[]
  initial_old,_=evaluate_head(model,'old_dev')
  peaks=[float(correct.float().mean()),float(initial_old.float().mean())];reason='budget_completed'
  for step,indices in enumerate(batches,1):
   idx=torch.tensor(indices);t=tables['train'];model.train();logits=model(t['x'][idx],t['parent'][idx]);y=t['y'][idx]
   losses=nn.functional.cross_entropy(logits,y,reduction='none');loss=(losses*weights[idx]).mean()
   mask=parent_natural[idx]
   if mask.any():loss+=.2*nn.functional.kl_div(logits[mask].log_softmax(-1),(t['parent'][idx][mask]/(temperature or 1)).softmax(-1),reduction='batchmean')
   assert torch.isfinite(loss);optimizer.zero_grad();loss.backward();nn.utils.clip_grad_norm_(model.parameters(),1);optimizer.step()
   if step%50:continue
   d,dc=evaluate_head(model,'dev');o,oc=evaluate_head(model,'old_dev');n,nc=evaluate_head(model,'train')
   lost=int((parent_dev&~d).sum());natural_lost=int((natural_mask&parent_natural&~n).sum())
   rates=[float(d.float().mean()),float(o.float().mean())];drop=any(a-b>=.1-1e-9 for a,b in zip(peaks,rates));candidate=(int(d.sum()),-dc)
   if not drop and lost==0 and natural_lost==0 and o.all() and candidate>key:key=candidate;best=copy.deepcopy(model.state_dict());selected=step
   history.append(dict(step=step,dev=int(d.sum()),dev_n=len(dev),dev_lost=lost,old=int(o.sum()),natural_lost=natural_lost,selected=selected))
   print(json.dumps(dict(temperature=temperature,**history[-1])),flush=True)
   if drop:reason='monitor_drop_10pp';break
   peaks=[max(a,b) for a,b in zip(peaks,rates)]
  model.load_state_dict(best);model.eval();results[str(temperature)]=dict(selected=selected,key=list(key),updates=step,stop=reason,history=history)
  torch.save(dict(weights=best,temperature=temperature,selected=selected,kind='ContextualReadout',encoder=encoder.spec,source_manager=active,feature_dim=len(mean)),RUN/f'temperature_{temperature}.pt')
  if best_overall is None or key>best_overall:best_overall=key;best_model=model;best_temperature=temperature
 save_json(DEST/'selection.json',results)
 if best_overall[0]/len(dev)<.90:
  save_json(DEST/'report.json',dict(status='development_gate_not_met',results=results,selected_temperature=best_temperature,final_opened=False,activated=False));return
 checkpoint=RUN/f'temperature_{best_temperature}.pt';shutil_copy=__import__('shutil').copy2;shutil_copy(checkpoint,RUN/'best.pt')
 tests={}
 for name,rows in [('fresh_final',final),('old_retention',old['combinations'])]:
  records=[];before_correct=0
  for start in range(0,len(rows),64):
   batch=rows[start:start+64];texts=[r['text'] for r in batch];features=encoder.contextual(texts)
   with torch.no_grad():parent=manager.model.run(texts)[0];logits=best_model(features,parent)
   pred=logits.argmax(-1);previous=parent.argmax(-1)
   for r,p,b in zip(batch,pred,previous):
    correct=int(p)==r['label'];pc=int(b)==r['label'];before_correct+=int(pc)
    records.append(dict(text=r['text'],expected=LABELS[r['label']],predicted=LABELS[int(p)],correct=correct,parent_correct=pc))
  tests[name]=dict(before=before_correct,after=sum(r['correct'] for r in records),n=len(rows),lost=sum(r['parent_correct'] and not r['correct'] for r in records),rows=records)
 save_json(DEST/'report.json',dict(status='completed',results=results,selected_temperature=best_temperature,tests=tests,encoder=encoder.spec,activated=False))
 (DEST/'WYNIKI.md').write_text('# Wcześniej uczony enkoder językowy\n\n'+'\n'.join(f"- {n}: {t['before']} → {t['after']}/{t['n']}, utracone {t['lost']}." for n,t in tests.items())+f'\n\nZamrożony model {encoder.spec["model"]} dostarcza lokalne wektory zdań. Uczono mały odczyt celu; temperatura0 oznacza odczyt bez ocen poprzedniego zarządcy, inne warianty je uwzględniają. Wcześniejsze uczenie języka pochodzi z zewnętrznego modelu, nie z TSI od zera. Etykiety są sprawdzone, nie pochodzą z surowych odpowiedzi modelu. Finał80 otwarto dopiero po wyborze konfiguracji i przejściu progu DEV90%. Syntetyczny benchmark, nie dowód uniwersalności.\n\n[Model źródłowy]({encoder.spec["source"]}); licencja {encoder.spec["license"]}.\n',encoding='utf-8')
 save_json(DEST/'progress.json',dict(status='completed',final_opened=True));print(json.dumps(dict(temperature=best_temperature,tests={n:[t['before'],t['after'],t['n'],t['lost']] for n,t in tests.items()})),flush=True)

if __name__=='__main__':main()

