"""Matched frozen / fine-tuned / scratch character encoder comparison."""
from local_scope import *

RUN=HERE/'representation_artifacts';DEST=OUT/'representation'

class RepresentationStudent(LocalScope):
 def __init__(self,teacher,memory,mode):
  super().__init__(teacher);self.mode=mode
  self.memory=copy.deepcopy(memory)
  for p in self.memory.parameters():p.requires_grad_(False)
  if mode!='frozen':
   for module in [self.memory.characters,self.memory.name_memory,self.memory.key_projection]:
    for p in module.parameters():p.requires_grad_(True)
  if mode=='scratch':
   for module in [self.memory.characters,self.memory.name_memory,self.memory.key_projection]:module.reset_parameters()
 def batch(self,texts,encoder):
  original,lengths=encoder.batch(texts)
  if self.mode=='frozen':return original,lengths,original
  words=[re.findall(r'\w+|[^\w\s]',t.lower()) for t in texts]
  unique=list(dict.fromkeys(w for ws in words for w in ws));index={w:i for i,w in enumerate(unique)}
  tokens=torch.zeros(len(unique),max(map(len,unique)),dtype=torch.long)
  for i,w in enumerate(unique):tokens[i,:len(w)]=torch.tensor([VOCAB[c] for c in w])
  vectors=self.memory.names(tokens)
  # Stack and pad preserve gradients into the character encoder; no cache.
  rows=[vectors[torch.tensor([index[w] for w in ws])] for ws in words]
  features=nn.utils.rnn.pad_sequence(rows,batch_first=True)
  return features,lengths,original
 def run(self,texts,encoder):
  x,lengths,original=self.batch(texts,encoder)
  packed=nn.utils.rnn.pack_padded_sequence(x,lengths,batch_first=True,enforce_sorted=False)
  packed,_=self.local(packed);seq,_=nn.utils.rnn.pad_packed_sequence(packed,batch_first=True,total_length=x.shape[1])
  valid=torch.arange(x.shape[1])[None,:]<lengths[:,None];tokens=self.tags(seq)
  pool=tokens.masked_fill(~valid[:,:,None],-1e4).logsumexp(1)-lengths.float().log()[:,None]
  mean=(seq*valid[:,:,None]).sum(1)/lengths[:,None]
  with torch.no_grad():parent=self.teacher(original,lengths)
  return parent+self.correction(torch.cat([pool,mean],-1)),tokens,parent

def measure(model,encoder,rows):
 records=[];loss=0;model.eval()
 with torch.no_grad():
  for offset in range(0,len(rows),64):
   batch=rows[offset:offset+64];logits=model.run([r['text'] for r in batch],encoder)[0]
   y=torch.tensor([r['label'] for r in batch]);loss+=float(nn.functional.cross_entropy(logits,y,reduction='sum'))
   for r,p in zip(batch,logits.argmax(-1)):
    records.append(dict(text=r['text'],expected=LABELS[r['label']],predicted=LABELS[int(p)],correct=int(p)==r['label']))
 return dict(n=len(rows),correct=sum(r['correct'] for r in records),ce=loss/len(rows),rows=records)

def final_cases():
 rows=[]
 for family,(positive,negative) in enumerate([('teraz ( chcę {x} )','teraz ( nie chcę {x} )'),('proszę o ( {x} )','proszę pominąć ( {x} )')]):
  for s in ['rozwiązania równania','pierwiastki równania','miejsca zerowe funkcji','wartości x']:
   for p in ['wykres funkcji','rysunek funkcji','grafikę funkcji','krzywą funkcji']:
    for label in range(3):
     a=(positive if label!=2 else negative).format(x=s);b=(positive if label!=0 else negative).format(x=p)
     for reverse in (False,True):rows.append(dict(text=b+' ; '+a if reverse else a+' ; '+b,label=label,family=family))
 return rows

def main():
 torch.set_num_threads(1);torch.manual_seed(15102048)
 if RUN.exists():raise RuntimeError('Refuse overwrite')
 RUN.mkdir();DEST.mkdir(parents=True)
 data=make_data();final=final_cases();old=json.loads((ART/'fixtures.json').read_text(encoding='utf-8'))
 assert not {r['text'] for r in data['train']+data['dev']}&{r['text'] for r in final}
 source=HERE/'compositional_consolidation_artifacts/candidate.pt';teacher=TaskRouter(256)
 teacher.load_state_dict(torch.load(source,weights_only=True)['weights']);teacher.eval()
 memory=TSISystem().reasoning.base.model;enc=FrozenFeatures(memory)
 common=LocalScope(teacher);shared={k:v.clone() for k,v in common.state_dict().items()}
 modes=['frozen','finetuned','scratch'];models={}
 for mode in modes:
  models[mode]=RepresentationStudent(teacher,memory,mode)
  models[mode].load_state_dict(shared,strict=False)
 rng=random.Random(15102048);batches=[rng.sample(data['train'],32)+rng.sample(old['train'],32) for _ in range(300)]
 protected=json.loads((ART/'protected_sources.json').read_text())
 save_json(RUN/'protocol.json',dict(modes=modes,data=data,final=final,batches=batches,budget=300,seed=15102048,parent_sha=sha(source),selection='Best DEV accuracy then CE with zero old DEV losses. Final only after all models selected. Stop 10pp DEV or old DEV drop from baseline/peak every25.',model='Identical BiGRU64 token tagger and residual classifier. Frozen previous TSI supplies identical baseline logits; only new branch word encoder differs. Finetuned and scratch have same character architecture; scratch is randomly initialized. Token and intent losses identical. Active global TSI memory untouched.',scope='Synthetic near-transfer syntax test, not authentic user corpus or general language benchmark. One seed. Equal batches and update ceiling, not equal trainable parameter counts.',trainable_parameters={m:sum(p.numel() for p in v.parameters() if p.requires_grad) for m,v in models.items()}))
 # Verify initial downstream equality and the differentiable fine-tuned input.
 probe=[r['text'] for r in data['train'][:8]]
 frozen_x=enc.batch(probe)[0];fine_x=models['finetuned'].batch(probe,enc)[0]
 assert torch.allclose(frozen_x,fine_x,atol=1e-6)
 fine_x.sum().backward();assert models['finetuned'].memory.key_projection.weight.grad is not None
 assert models['finetuned'].memory.key_projection.weight.grad.abs().sum()>0
 models['finetuned'].zero_grad()
 results={}
 for mode,m in models.items():
  parameters=[p for p in m.parameters() if p.requires_grad];opt=torch.optim.AdamW(parameters,lr=.001,weight_decay=0)
  base_old=measure(m,enc,old['dev']);base_dev=measure(m,enc,data['dev'])
  key=(base_dev['correct'],-base_dev['ce']);best=copy.deepcopy(m.state_dict());selected=0;history=[]
  peaks=[base_old['correct']/base_old['n'],base_dev['correct']/base_dev['n']];reason='budget_completed'
  for step,batch in enumerate(batches,1):
   m.train();logits,tokens,parent=m.run([r['text'] for r in batch],enc)
   targets=torch.full(tokens.shape[:2],-100,dtype=torch.long)
   for i,r in enumerate(batch[:32]):targets[i,:len(r['tags'])]=torch.tensor(r['tags'])
   loss=nn.functional.cross_entropy(logits,torch.tensor([r['label'] for r in batch]))+nn.functional.cross_entropy(tokens.flatten(0,1),targets.flatten())
   loss+=nn.functional.kl_div(logits[32:].log_softmax(-1),parent[32:].softmax(-1),reduction='batchmean')
   assert torch.isfinite(loss);opt.zero_grad();loss.backward();nn.utils.clip_grad_norm_(parameters,1);opt.step()
   if step%25:continue
   o=measure(m,enc,old['dev']);d=measure(m,enc,data['dev'])
   lost=sum(a['correct'] and not b['correct'] for a,b in zip(base_old['rows'],o['rows']))
   rates=[o['correct']/o['n'],d['correct']/d['n']];drop=any(a-b>=.10-1e-9 for a,b in zip(peaks,rates));k=(d['correct'],-d['ce'])
   if not drop and lost==0 and k>key:key=k;selected=step;best=copy.deepcopy(m.state_dict())
   history.append(dict(step=step,dev=d['correct'],dev_n=d['n'],old=o['correct'],old_lost=lost,selected=selected))
   save_json(DEST/'progress.json',dict(status='running',mode=mode,history=history));print(json.dumps(dict(mode=mode,**history[-1])),flush=True)
   if drop:reason='monitor_drop_10pp';break
   peaks=[max(a,b) for a,b in zip(peaks,rates)]
  torch.save(dict(weights=best,mode=mode,selected=selected,kind='RepresentationStudent'),RUN/(mode+'.pt'))
  results[mode]=dict(updates=step,stop=reason,selected=selected,history=history)
  save_json(DEST/'selection.json',results)
 # No final predictions influence any other arm's checkpoint selection.
 for mode,m in models.items():
  m.load_state_dict(torch.load(RUN/(mode+'.pt'),weights_only=True)['weights']);m.eval();tests={}
  for name,rows in [('fresh_syntax',final),('old_retention',old['combinations']),('revealed_lexical_diagnostic',data['final'])]:
   before=evaluate(teacher,enc,rows);after=measure(m,enc,rows)
   tests[name]=dict(before=before['correct'],after=after['correct'],n=after['n'],lost=sum(a['correct'] and not b['correct'] for a,b in zip(before['rows'],after['rows'])),rows=after['rows'])
  results[mode]['tests']=tests
  assert all(torch.equal(v,teacher.state_dict()[k]) for k,v in m.teacher.state_dict().items())
 assert all(sha(p)==s for p,s in protected.items())
 save_json(DEST/'report.json',dict(results=results,activated=False,protected_sources_unchanged=True))
 lines=['# Porównanie reprezentacji wejścia','', '| Reprezentacja | Nowa składnia: przed → po | Utracone poprawne | Wcześniejsze zadania | Utracone | Wybrany krok |','|---|---|---|---|---|---|']
 for mode,r in results.items():
  t=r['tests']['fresh_syntax'];o=r['tests']['old_retention']
  lines.append(f"| {mode} | {t['before']} → {t['after']}/{t['n']} | {t['lost']} | {o['after']}/{o['n']} | {o['lost']} | {r['selected']} |")
 lines+=['','Identyczne partie, wspólne początkowe wagi części zdaniowej, ta sama funkcja straty i limit 300 kroków. Liczba parametrów uczonych różni się: zamrożony enkoder nie otrzymuje gradientów. Dostrajana i nowa reprezentacja używają tej samej architektury znakowej. Aktywny model i poprzedni zarządca są zamrożone; zmienia się tylko nowa gałąź korekcyjna. Dlatego wynik nie rozstrzyga wszystkich możliwych architektur TSI.','', 'Syntetyczny test 192 nowych zdań ze znanym słownictwem; sprawdza bliskie przenoszenie składni, nie ogólne rozumienie polskiego. Test końcowy otwarto dopiero po wyborze wszystkich trzech modeli. Jedno ziarno losowe. Nie wdrożono żadnego modelu. Szczegóły, utraty poszczególnych przypadków i diagnostyka znanych wcześniejszych konstrukcji: report.json.']
 (DEST/'WYNIKI.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
 save_json(DEST/'progress.json',dict(status='completed',activated=False))
 save_json(OUT/'STATUS.json',dict(status='experiments_completed',last_trial='representation',original_files_verified=len(protected),problem_resolved=False,new_model_activated=False,scheduled_background_work=False))
 print(json.dumps({m:dict(selected=r['selected'],updates=r['updates'],tests={k:[t['before'],t['after'],t['n'],t['lost']] for k,t in r['tests'].items()}) for m,r in results.items()}),flush=True)

if __name__=='__main__':main()
