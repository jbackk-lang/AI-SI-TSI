"""Direct neural intent learner with complete curriculum coverage per epoch."""
from trial import *
import copy, math

RUN=HERE/'full_coverage_artifacts';DEST=OUT/'full_coverage'

class DirectRouter(nn.Module):
 def __init__(self,word_index):
  super().__init__();self.word_index=word_index;self.text_cache={};self.byte_cache={}
  self.words=nn.Embedding(len(word_index)+2,64,padding_idx=0)
  self.characters=nn.Embedding(257,24,padding_idx=0)
  self.conv3=nn.Conv1d(24,32,3,padding=1);self.conv5=nn.Conv1d(24,32,5,padding=2)
  self.norm=nn.LayerNorm(128);self.context=nn.GRU(128,96,bidirectional=True,batch_first=True)
  self.attention=nn.Linear(192,3)
  self.classifier=nn.Sequential(nn.Linear(768,128),nn.Tanh(),nn.Dropout(.1),nn.Linear(128,5))
  self.tag_head=nn.Linear(192,5)
 def tokenize(self,text):
  if not isinstance(text,str) or not text.strip() or len(text)>256:raise ValueError('Expected text of length 1..256')
  if text not in self.text_cache:self.text_cache[text]=re.findall(r'\w+|[^\w\s]',text.lower())
  return self.text_cache[text]
 def encode(self,texts):
  words=[self.tokenize(t) for t in texts];unique=list(dict.fromkeys(w for ws in words for w in ws));lookup={w:i for i,w in enumerate(unique)}
  for w in unique:
   if w not in self.byte_cache:self.byte_cache[w]=[b+1 for b in w.encode('utf-8')]
  maxchars=max(len(self.byte_cache[w]) for w in unique)
  chars=torch.zeros(len(unique),maxchars,dtype=torch.long)
  for i,w in enumerate(unique):chars[i,:len(self.byte_cache[w])]=torch.tensor(self.byte_cache[w])
  c=self.characters(chars).transpose(1,2);mask=chars.ne(0)[:,None,:]
  lexical=torch.cat([layer(c).tanh().masked_fill(~mask,-1e4).amax(-1) for layer in (self.conv3,self.conv5)],-1)
  ids=torch.tensor([self.word_index.get(w,1) for w in unique])
  if self.training:ids=ids.masked_fill(torch.rand(ids.shape)<.1,1)
  vectors=self.norm(torch.cat([self.words(ids),lexical],-1))
  rows=[vectors[torch.tensor([lookup[w] for w in ws])] for ws in words]
  x=nn.utils.rnn.pad_sequence(rows,batch_first=True);lengths=torch.tensor([len(ws) for ws in words])
  packed=nn.utils.rnn.pack_padded_sequence(x,lengths,batch_first=True,enforce_sorted=False)
  packed,_=self.context(packed);seq,_=nn.utils.rnn.pad_packed_sequence(packed,batch_first=True,total_length=x.shape[1])
  valid=torch.arange(seq.shape[1])[None,:]<lengths[:,None]
  return seq,valid,lengths
 def readout(self,seq,valid,lengths):
  attention=self.attention(seq).transpose(1,2).masked_fill(~valid[:,None,:],-1e4).softmax(-1)
  pooled=(attention@seq).flatten(1);mean=(seq*valid[:,:,None]).sum(1)/lengths[:,None]
  return self.classifier(torch.cat([pooled,mean],-1)),self.tag_head(seq)
 def run(self,texts):return self.readout(*self.encode(texts))

def measure_direct(model,rows):
 model.eval();records=[];ce=0
 with torch.no_grad():
  for offset in range(0,len(rows),64):
   batch=rows[offset:offset+64];logits=model.run([r['text'] for r in batch])[0];y=torch.tensor([r['label'] for r in batch])
   ce+=float(nn.functional.cross_entropy(logits,y,reduction='sum'))
   for r,p in zip(batch,logits.argmax(-1)):
    records.append(dict(text=r['text'],expected=LABELS[r['label']],predicted=LABELS[int(p)],correct=int(p)==r['label']))
 return dict(correct=sum(r['correct'] for r in records),n=len(records),ce=ce/len(records),rows=records)

def fresh_final():
 groups=[
 ['wyznacz wszystkie pierwiastki równania ale pomiń jego obraz graficzny','proszę podać liczby spełniające równanie nie trzeba wykresu','potrzebuję obliczenia zer funkcji bez dodatkowej grafiki','same rozwiązania mi wystarczą nie pokazuj krzywej','najpierw policz wartości x na rysowaniu mi nie zależy','nie dołączaj wykresu chcę wyłącznie wynik rozwiązania','zajmij się tylko pierwiastkami funkcji rysunek jest zbędny','oblicz niewiadomą i nie wykonuj części graficznej'],
 ['wyznacz wszystkie pierwiastki równania i dołącz jego obraz graficzny','proszę podać liczby spełniające równanie i pokazać wykres','potrzebuję obliczenia zer funkcji z dodatkową grafiką','rozwiązania wraz z krzywą są mi potrzebne','najpierw policz wartości x następnie wykonaj rysunek','dołącz wykres chcę również wynik rozwiązania','zajmij się pierwiastkami funkcji a rysunek także przygotuj','oblicz niewiadomą i wykonaj część graficzną'],
 ['pomiń wszystkie pierwiastki równania pokaż tylko jego obraz graficzny','nie podawaj liczb spełniających równanie chcę sam wykres','potrzebuję grafiki funkcji bez obliczania jej zer','sama krzywa mi wystarczy rozwiązań nie szukaj','nie licz wartości x zależy mi na samym rysunku','dołącz jedynie wykres wynik rozwiązania jest zbędny','zajmij się tylko rysunkiem funkcji pierwiastki pomiń','nie obliczaj niewiadomej wykonaj część graficzną'],
 ['proszę pomóc sprecyzować rodzaj zadania dla mojego wyrażenia','mam równanie ale jeszcze nie wybrałem co z nim zrobić','nie potrafię powiedzieć jaki wynik jest mi potrzebny','cel moich obliczeń wymaga jeszcze ustalenia','zanim zaczniesz muszę określić rodzaj działania','chciałbym uzyskać pomoc ale nie sformułowałem zadania','potrzebuję dopytania o oczekiwany rezultat','na razie przekazuję same dane bez określonego celu'],
 ['wyznacz drugą pochodną funkcji i pokaż jej przebieg','prześlij rozwiązanie równania pocztą do odbiorcy','oblicz całkę oznaczoną i wyślij mi wynik','usuń z dysku katalog zawierający obrazy funkcji','zarezerwuj pokój na konferencję matematyczną','podaj bieżącą prognozę temperatur i wykonaj wykres','przetłumacz opis rozwiązania na język włoski','uruchom urządzenie przemysłowe według równania']]
 return [dict(text=t,label=i) for i,g in enumerate(groups) for t in g]

def main():
 torch.set_num_threads(1);torch.manual_seed(15102050);random.seed(15102050)
 if RUN.exists():raise RuntimeError('Existing direct experiment; do not overwrite')
 RUN.mkdir();DEST.mkdir(parents=True)
 previous=json.loads((HERE/'calibrated_artifacts/protocol.json').read_text(encoding='utf-8'))
 old=json.loads((ART/'fixtures.json').read_text(encoding='utf-8'))
 dev=previous['dev'];final=fresh_final()
 raw=previous['train']+previous['final'];exclude={r['text'] for r in dev+final+old['dev']+old['combinations']}
 assert not {r['text'] for r in final}&{r['text'] for r in raw+old['train']+dev}
 train=[r for r in raw if r['text'] not in exclude];unique={r['text']:r for r in train};train=list(unique.values())
 word_index={w:i+2 for i,w in enumerate(sorted({w for r in train+old['train'] for w in re.findall(r'\w+|[^\w\s]',r['text'].lower())}))}
 groups=[[i for i,r in enumerate(train) if r['label']==label] for label in range(5)]
 epochs=6;largest=max(map(len,groups));schedule=[];rng=random.Random(15102050)
 for epoch in range(epochs):
  order=[]
  for group in groups:order+=group+rng.choices(group,k=largest-len(group))
  rng.shuffle(order)
  assert set(order)==set(range(len(train)))
  for start in range(0,len(order),48):schedule.append(dict(epoch=epoch,indices=order[start:start+48],replay=rng.sample(range(len(old['train'])),16)))
 protected=json.loads((ART/'protected_sources.json').read_text());active=json.loads((HERE/'active_manager.json').read_text(encoding='utf-8'))
 protocol=dict(train=train,old_train=old['train'],dev=dev,final=final,word_index=word_index,schedule=schedule,epochs=epochs,seed=15102050,starting_active=active,selection='Maximise human DEV accuracy, then CE; only with old DEV zero losses relative to active parent (240/240). Check every200 and final scheduled step. Stop 10pp human DEV or old DEV decline from peak; never deploy while training.',acceptance='Fresh final >=90%, no parent-correct final losses, old retention zero loss, full execution >=90%. New final opened once after selection.',coverage='Every TRAIN example at least once per epoch; class-balanced by filling smaller classes, plus 16 old TRAIN replay rows per update.',architecture='New direct neural word+byte-CNN -> BiGRU96 -> learned attention classifier. No old logits added. Word vocabulary from TRAIN only, unknown-word dropout for character generalisation; auxiliary token targets only for annotated rows.',scope='Synthetic bounded math intent benchmark, not universal language or authentic user corpus.')
 save_json(RUN/'protocol.json',protocol)
 model=DirectRouter(word_index);opt=torch.optim.AdamW(model.parameters(),lr=.001,weight_decay=.01)
 scheduler=torch.optim.lr_scheduler.CosineAnnealingLR(opt,T_max=len(schedule),eta_min=.00015)
 initial=measure_direct(model,dev);initial_old=measure_direct(model,old['dev'])
 peaks=[initial['correct']/initial['n'],initial_old['correct']/initial_old['n']]
 best_key=(-1,float('-inf'));best=None;selected=0;history=[];reason='budget_completed';visited=set();stable=0
 for step,entry in enumerate(schedule,1):
  batch=[train[i] for i in entry['indices']]+[old['train'][i] for i in entry['replay']];visited.update(entry['indices'])
  model.train();logits,tokens=model.run([r['text'] for r in batch]);loss=nn.functional.cross_entropy(logits,torch.tensor([r['label'] for r in batch]))
  tagged=[i for i,r in enumerate(batch) if 'tags' in r]
  if tagged:
   target=torch.full(tokens.shape[:2],-100,dtype=torch.long)
   for i in tagged:target[i,:len(batch[i]['tags'])]=torch.tensor(batch[i]['tags'])
   loss+=.15*nn.functional.cross_entropy(tokens.flatten(0,1),target.flatten())
  assert torch.isfinite(loss);opt.zero_grad();loss.backward();nn.utils.clip_grad_norm_(model.parameters(),1);opt.step();scheduler.step()
  if step%200 and step!=len(schedule):continue
  d=measure_direct(model,dev);o=measure_direct(model,old['dev']);rates=[d['correct']/d['n'],o['correct']/o['n']]
  drop=any(a-b>=.10-1e-9 for a,b in zip(peaks,rates));key=(d['correct'],-d['ce'])
  if not drop and o['correct']==o['n'] and key>best_key:best_key=key;selected=step;best=copy.deepcopy(model.state_dict());torch.save(dict(weights=best,word_index=word_index,selected=step,kind='DirectRouter'),RUN/'best.pt')
  history.append(dict(step=step,epoch=entry['epoch'],visited=len(visited),train_n=len(train),dev=d['correct'],dev_n=d['n'],old=o['correct'],old_n=o['n'],loss=float(loss.detach()),selected=selected))
  state=dict(weights=model.state_dict(),word_index=word_index,optimizer=opt.state_dict(),scheduler=scheduler.state_dict(),next_schedule_index=step,history=history,peaks=peaks,best_key=best_key,selected=selected,visited=list(visited),torch_rng=torch.get_rng_state(),python_rng=random.getstate(),protocol_sha=sha(RUN/'protocol.json'))
  torch.save(state,RUN/'latest.pt');save_json(DEST/'progress.json',dict(status='running',history=history));print(json.dumps(history[-1]),flush=True)
  if drop:reason='monitor_drop_10pp';break
  peaks=[max(a,b) for a,b in zip(peaks,rates)]
  stable=stable+1 if d['correct']/d['n']>=.95 and o['correct']==o['n'] else 0
  if stable>=3:reason='development_target_stable_three_checks';break
 if best is None:
  save_json(DEST/'report.json',dict(status='no_retention_eligible_candidate',updates=step,stop=reason,history=history,activated=False));return
 model.load_state_dict(best);model.eval()
 from runtime import ExperimentalManager
 from representation_study import measure
 parent=ExperimentalManager();tests={}
 for name,rows in [('fresh_final',final),('old_retention',old['combinations'])]:
  before=measure(parent.model,parent.encoder,rows);after=measure_direct(model,rows)
  tests[name]=dict(before=before['correct'],after=after['correct'],n=after['n'],lost=sum(a['correct'] and not b['correct'] for a,b in zip(before['rows'],after['rows'])),rows=[dict(**b,parent_correct=a['correct']) for a,b in zip(before['rows'],after['rows'])])
 assert all(sha(p)==s for p,s in protected.items())
 save_json(DEST/'report.json',dict(status='completed',updates=step,stop=reason,selected=selected,history=history,tests=tests,activated=False,protected_sources_unchanged=True))
 lines=['# Pełne pokrycie danych i bezpośrednie uczenie celu','']
 for name,t in tests.items():lines.append(f"- {name}: {t['before']} → {t['after']}/{t['n']}, utracone {t['lost']}.")
 lines+=['',f'Wykonano {step} aktualizacji; wybrany krok {selected}; powód zakończenia {reason}. Przykłady TRAIN napotkane {len(visited)}/{len(train)}. Syntetyczny nowy finał 40 poleceń pięciu klas zarezerwowano przed nauką. Sieć przewiduje bez parsera i bez dodawania ocen starego modelu. Wcześniej ujawnione finały stanowią teraz jawny materiał treningowy. Brak automatycznej aktywacji przed weryfikacją pełnego wykonania.']
 (DEST/'WYNIKI.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');save_json(DEST/'progress.json',dict(status='completed',updates=step,selected=selected))
 print(json.dumps(dict(selected=selected,tests={n:[t['before'],t['after'],t['n'],t['lost']] for n,t in tests.items()})),flush=True)

if __name__=='__main__':main()
