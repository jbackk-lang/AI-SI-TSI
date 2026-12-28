"""Separate task status from signed action decisions in a neural manager."""
from full_coverage import *
from scope_repair import focused_data
import difflib

RUN=HERE/'factor_artifacts';DEST=OUT/'factor'

class FactorRouter(DirectRouter):
 def __init__(self,word_index):
  super().__init__(word_index)
  self.status_attention=nn.Linear(192,1);self.status_correction=nn.Linear(192,3)
  self.slot_correction=nn.Linear(5,2)
  for layer in (self.status_attention,self.status_correction,self.slot_correction):nn.init.zeros_(layer.weight);nn.init.zeros_(layer.bias)
 def components(self,texts):
  seq,valid,lengths=self.encode(texts);original,tags=self.readout(seq,valid,lengths)
  attention=self.status_attention(seq).squeeze(-1).masked_fill(~valid,-1e4).softmax(-1)
  status=torch.stack([original[:,:3].logsumexp(-1),original[:,3],original[:,4]],-1)+self.status_correction((seq*attention[:,:,None]).sum(1))
  token_pool=tags.log_softmax(-1).masked_fill(~valid[:,:,None],-1e4).logsumexp(1)-lengths.float().log()[:,None]
  actions=torch.stack([original[:,1]-original[:,2],original[:,1]-original[:,0]],-1)+self.slot_correction(token_pool)
  joint=torch.stack([actions[:,0],actions.sum(-1),actions[:,1]],-1)
  logits=torch.cat([status[:,0:1]+joint.log_softmax(-1),status[:,1:]],-1)
  return logits,tags,status,actions
 def run(self,texts):return self.components(texts)[:2]

def training_data():
 original,focus_dev=focused_data();new=[]
 edits=[
  [(' jest zbędny',' nie jest potrzebny'),(' jest zbędna',' nie jest potrzebna'),(' jest zbędne',' nie jest potrzebne'),(' są zbędne',' nie są potrzebne')],
  [(' jest potrzebny',' jest mi potrzebny'),(' jest potrzebna',' jest mi potrzebna'),(' jest potrzebne',' jest mi potrzebne'),(' są potrzebne',' są mi potrzebne'),(' jest zbędny',' nie jest mi potrzebny'),(' jest zbędna',' nie jest mi potrzebna'),(' jest zbędne',' nie jest mi potrzebne'),(' są zbędne',' nie są mi potrzebne')],
  [(' jest potrzebny',' jest wymagany'),(' jest potrzebna',' jest wymagana'),(' jest potrzebne',' jest wymagane'),(' są potrzebne',' są wymagane'),(' jest zbędny',' nie jest wymagany'),(' jest zbędna',' nie jest wymagana'),(' jest zbędne',' nie jest wymagane'),(' są zbędne',' nie są wymagane')],
  [('nie potrzebuję ','rezygnuję z '),('nie chcę otrzymać ','zrezygnuj z '),('nie dołączaj ','zrezygnuj z ')],
  [(' pomiń',' możesz pominąć')],
  [('potrzebuję ','nie rezygnuj z ')],
 ]
 for row in original:
  for replacements in edits:
   text=row['text']
   for before,after in replacements:text=text.replace(before,after)
   if text==row['text'] or len(text)>256:continue
   # Align unchanged noun tokens; inserted operator words have target OTHER.
   a=re.findall(r'\w+|[^\w\s]',row['text'].lower());b=re.findall(r'\w+|[^\w\s]',text.lower());tags=[0]*len(b)
   for match in difflib.SequenceMatcher(a=a,b=b,autojunk=False).get_matching_blocks():
    tags[match.b:match.b+match.size]=row['tags'][match.a:match.a+match.size]
   new.append(dict(text=text,label=row['label'],tags=tags))
 # The last edit is safe only for positive "potrzebuję"; exclude transformed
 # clauses that were preceded by "nie" and would become double negation.
 new=[r for r in new if 'nie nie rezygnuj' not in r['text']]
 pool={r['text']:r for r in original+new};rng=random.Random(15102052)
 focus=sum([rng.sample([r for r in pool.values() if r['label']==y],4000) for y in range(3)],[])
 solves=['rozwiązania równania','pierwiastki funkcji','zera funkcji','wartości x','rozwiązanie']
 plots=['wykres funkcji','rysunek funkcji','grafikę funkcji','krzywą funkcji','wizualizację funkcji']
 operations=[('wyślij wynik klientowi','nie wysyłaj wyniku klientowi'),('prześlij obraz pocztą','nie przesyłaj obrazu pocztą'),('opublikuj rezultat w internecie','nie publikuj rezultatu w internecie'),('usuń plik z wynikiem','nie usuwaj pliku z wynikiem'),('przetłumacz wynik na angielski','nie tłumacz wyniku na angielski'),('oblicz pochodną funkcji','nie obliczaj pochodnej funkcji'),('wyznacz całkę funkcji','nie wyznaczaj całki funkcji')]
 mixed=[]
 for s in solves:
  for p in plots:
   for label,base in enumerate(['podaj '+s,'podaj '+s+' i pokaż '+p,'pokaż '+p]):
    for positive,negative in operations:
     mixed.extend([dict(text=base+' ; '+positive,label=4),dict(text=base+' ; '+negative,label=label)])
 unclear=['nie dołączyłem instrukcji do danych','potrzebuję ustalenia oczekiwanego rezultatu','brakuje sprecyzowania celu mojej pracy','chcę najpierw ustalić zakres polecenia','proszę dopytać o rodzaj działania','nie zdecydowałem jaki wynik wybrać','mam dane ale nie wiem jakie zadanie zlecić','chciałbym sprecyzować cel dla równania','jeszcze nie wskazałem oczekiwanego działania','nie podałem instrukcji co obliczyć','pomóż mi określić oczekiwany rezultat','potrzebuję pomocy w wybraniu rodzaju zadania','moje polecenie wymaga dodatkowych pytań','nie ustaliłem czy chcę obliczeń czy grafiki','muszę dopiero określić cel dla funkcji','nie umiem sprecyzować celu zadania','proszę ustalić ze mną czego potrzebuję','mam samo wyrażenie bez instrukcji','na razie nie wybrałem żadnego działania','chciałbym doprecyzowania mojego polecenia']
 mixed.extend(dict(text=p+t+s,label=3) for t in unclear for p in ['','proszę ','w tej chwili '] for s in ['',' w tym zadaniu',' dla podanych danych'])
 return focus,focus_dev,mixed

def fresh_final():
 groups=[
 ['wykresu nie potrzebuję interesują mnie tylko rozwiązania','rozwiąż równanie rysunek jest mi zbędny','wartości niewiadomej są wymagane krzywa nie jest wymagana','chcę samych pierwiastków zrezygnuj z grafiki','rozwiązania przygotuj nie wykonuj rysowania','nie wysyłaj wyniku podaj tylko pierwiastki','pomiń część graficzną i oblicz miejsca zerowe','proszę o rozwiązanie bez dodawania wizualizacji'],
 ['wykresu potrzebuję interesują mnie również rozwiązania','rozwiąż równanie rysunek także jest potrzebny','wartości niewiadomej i krzywa są wymagane','chcę pierwiastków oraz grafiki','rozwiązania przygotuj wykonaj również rysowanie','nie wysyłaj wyniku podaj pierwiastki i wykres','wykonaj część graficzną i oblicz miejsca zerowe','proszę o rozwiązanie z dodaniem wizualizacji'],
 ['rozwiązań nie potrzebuję interesuje mnie tylko wykres','narysuj funkcję rozwiązanie jest mi zbędne','krzywa jest wymagana wartości niewiadomej nie są wymagane','chcę samej grafiki zrezygnuj z pierwiastków','rysowanie przygotuj nie wykonuj obliczenia pierwiastków','nie wysyłaj wyniku pokaż tylko wykres','pomiń miejsca zerowe i wykonaj część graficzną','proszę o wizualizację bez dodawania rozwiązania'],
 ['nie dołączam jeszcze instrukcji podaję jedynie dane','potrzebuję wyjaśnienia czego brakuje w moim poleceniu','proszę pomóc ustalić oczekiwane działanie dla równania','nie jestem pewien jaki rodzaj obliczenia wybrać','nie wskazałem jeszcze co mam otrzymać','trzeba dopiero sprecyzować zakres mojego zadania','chciałbym najpierw odpowiedzieć na pytania o cel','moje dane są gotowe ale instrukcja wymaga uzupełnienia'],
 ['podaj pierwiastki i wyślij wynik pocztą do klienta','pokaż wykres oraz opublikuj go w internecie','oblicz pochodną i narysuj jej wykres','prześlij rozwiązania oraz obraz funkcji pocztą','usuń plik z gotowym wynikiem obliczeń','przetłumacz wyniki i opis wykresu na francuski','wyznacz całkę funkcji zamiast szukania jej pierwiastków','kup bilet i narysuj wykres ceny przejazdu']]
 return [dict(text=t,label=i) for i,g in enumerate(groups) for t in g]

def main():
 torch.set_num_threads(1);torch.manual_seed(15102052);random.seed(15102052)
 if RUN.exists():raise RuntimeError('Existing factor experiment')
 RUN.mkdir();DEST.mkdir(parents=True)
 previous=json.loads((HERE/'scope_repair_artifacts/protocol.json').read_text(encoding='utf-8'))
 old=json.loads((ART/'fixtures.json').read_text(encoding='utf-8'));dev=previous['dev'];final=fresh_final()
 focus,focus_dev,mixed=training_data();raw=previous['base']+previous['final']
 exclude={r['text'] for r in dev+focus_dev+final+old['dev']+old['combinations']}
 assert not {r['text'] for r in final}&{r['text'] for r in raw+focus+mixed+dev}
 base=[r for r in raw if r['text'] not in exclude];focus=[r for r in focus if r['text'] not in exclude];mixed=[r for r in mixed if r['text'] not in exclude]
 active=json.loads((HERE/'active_manager.json').read_text(encoding='utf-8'));assert active['model_kind']=='direct_neural'
 cp=torch.load(active['checkpoint'],weights_only=True);index=dict(cp['word_index'])
 for w in sorted({w for r in base+focus+mixed for w in re.findall(r'\w+|[^\w\s]',r['text'].lower())}-set(index)):index[w]=len(index)+2
 model=FactorRouter(index);expanded={k:v.clone() for k,v in model.state_dict().items()}
 for k,v in cp['weights'].items():
  if k=='words.weight':expanded[k][:len(v)]=v;expanded[k][len(v):]=v[1]
  else:expanded[k]=v.clone()
 model.load_state_dict(expanded)
 reference=DirectRouter(cp['word_index']);reference.load_state_dict(cp['weights']);reference.eval()
 for p in reference.parameters():p.requires_grad_(False)
 with torch.no_grad():
  model.eval();probe=[r['text'] for r in final+mixed[:8]]
  assert torch.allclose(model.run(probe)[0],reference.run(probe)[0],atol=1e-4,rtol=1e-5)
 rng=random.Random(15102052);schedule=[]
 for epoch in range(3):
  orders=[list(range(len(rows))) for rows in (base,focus,mixed)]
  for order in orders:rng.shuffle(order)
  steps=max(math.ceil(len(order)/n) for order,n in zip(orders,[20,20,8]))
  for step in range(steps):schedule.append(dict(epoch=epoch,base=[orders[0][(step*20+i)%len(orders[0])] for i in range(20)],focus=[orders[1][(step*20+i)%len(orders[1])] for i in range(20)],mixed=[orders[2][(step*8+i)%len(orders[2])] for i in range(8)],replay=rng.sample(range(len(old['train'])),16)))
 protected=json.loads((ART/'protected_sources.json').read_text())
 save_json(RUN/'protocol.json',dict(base=base,focus=focus,mixed=mixed,focus_dev=focus_dev,dev=dev,final=final,schedule=schedule,seed=15102052,starting_active=active,word_index=index,selection='Human DEV then held scope DEV then CE; old DEV 240/240 required. Check200; stop10pp DEV or old DEV decline from peak. Final after selection only.',architecture='FactorRouter: separate executable/clarify/unsupported status and two learned signed action energies; token-scope supervision. Exact initial function transfer from deployed neural manager, no parser or lexical rules at inference.',coverage='Every base, focused and mixed example per epoch, three epochs.',acceptance='Fresh final >=90%, zero parent-correct final losses, old retention zero losses, full execution >=90%.',scope='Synthetic five-label math intents. Disclosed historical finals are TRAIN; final40 held aside before this trial. No universality claim.'))
 opt=torch.optim.AdamW(model.parameters(),lr=.00015,weight_decay=.01);scheduler=torch.optim.lr_scheduler.CosineAnnealingLR(opt,T_max=len(schedule),eta_min=.00003)
 d0=measure_direct(model,dev);o0=measure_direct(model,old['dev']);f0=measure_direct(model,focus_dev)
 key=(d0['correct'],f0['correct'],-d0['ce']-f0['ce']);best=copy.deepcopy(model.state_dict());selected=0;history=[];peaks=[d0['correct']/d0['n'],o0['correct']/o0['n']];reason='budget_completed'
 for step,entry in enumerate(schedule,1):
  batch=[base[i] for i in entry['base']]+[focus[i] for i in entry['focus']]+[mixed[i] for i in entry['mixed']]+[old['train'][i] for i in entry['replay']]
  model.train();texts=[r['text'] for r in batch];logits,tokens,status,actions=model.components(texts);labels=torch.tensor([r['label'] for r in batch])
  status_labels=torch.where(labels<3,0,labels-2)
  loss=nn.functional.cross_entropy(logits,labels)+.7*nn.functional.cross_entropy(status,status_labels)
  mask=labels<3;y=labels[mask];targets=torch.stack([y!=2,y!=0],-1).float()
  loss+=.5*nn.functional.binary_cross_entropy_with_logits(actions[mask],targets)
  with torch.no_grad():parent=reference.run(texts[-16:])[0]
  loss+=.5*nn.functional.kl_div(logits[-16:].log_softmax(-1),parent.softmax(-1),reduction='batchmean')
  target=torch.full(tokens.shape[:2],-100,dtype=torch.long)
  for i,r in enumerate(batch):
   if 'tags' in r:target[i,:len(r['tags'])]=torch.tensor(r['tags'])
  loss+=.3*nn.functional.cross_entropy(tokens.flatten(0,1),target.flatten())
  assert torch.isfinite(loss);opt.zero_grad();loss.backward();nn.utils.clip_grad_norm_(model.parameters(),1);opt.step();scheduler.step()
  if step%200 and step!=len(schedule):continue
  d=measure_direct(model,dev);o=measure_direct(model,old['dev']);f=measure_direct(model,focus_dev)
  rates=[d['correct']/d['n'],o['correct']/o['n']];drop=any(a-b>=.1-1e-9 for a,b in zip(peaks,rates));candidate=(d['correct'],f['correct'],-d['ce']-f['ce'])
  if not drop and o['correct']==o['n'] and candidate>key:key=candidate;selected=step;best=copy.deepcopy(model.state_dict())
  history.append(dict(step=step,dev=d['correct'],dev_n=d['n'],scope=f['correct'],scope_n=f['n'],old=o['correct'],old_n=o['n'],selected=selected))
  torch.save(dict(weights=model.state_dict(),word_index=index,optimizer=opt.state_dict(),scheduler=scheduler.state_dict(),next_schedule_index=step,torch_rng=torch.get_rng_state(),python_rng=random.getstate(),history=history),RUN/'latest.pt')
  save_json(DEST/'progress.json',dict(status='running',history=history));print(json.dumps(history[-1]),flush=True)
  if drop:reason='monitor_drop_10pp';break
  peaks=[max(a,b) for a,b in zip(peaks,rates)]
 model.load_state_dict(best);model.eval();torch.save(dict(weights=best,word_index=index,selected=selected,kind='FactorRouter'),RUN/'best.pt')
 tests={}
 for name,rows in [('fresh_final',final),('old_retention',old['combinations']),('revealed_previous_final',previous['final'])]:
  a=measure_direct(reference,rows);b=measure_direct(model,rows)
  tests[name]=dict(before=a['correct'],after=b['correct'],n=b['n'],lost=sum(x['correct'] and not y['correct'] for x,y in zip(a['rows'],b['rows'])),rows=[dict(**y,parent_correct=x['correct']) for x,y in zip(a['rows'],b['rows'])])
 assert all(sha(p)==s for p,s in protected.items())
 save_json(DEST/'report.json',dict(status='completed',updates=step,selected=selected,stop=reason,history=history,tests=tests,activated=False,protected_sources_unchanged=True))
 lines=['# Rozdzielenie celu i statusu zadania','']
 for name,t in tests.items():lines.append(f"- {name}: {t['before']} → {t['after']}/{t['n']}; utracone {t['lost']}.")
 lines+=['',f'Wybrany krok {selected}, wykonane {step} ({reason}). Oddzielnie nadzorowano status zadania i dwie decyzje o działaniach. Pary kontrfaktyczne obejmują także żądanie wysłania wyniku i zakaz jego wysyłania. Wnioskowanie jest neuronowe, bez parsera. Finał 40 zdań jest syntetyczny i został zarezerwowany przed nauką. Wcześniejsze finały są jawnym TRAIN.']
 (DEST/'WYNIKI.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');save_json(DEST/'progress.json',dict(status='completed',selected=selected))
 print(json.dumps(dict(selected=selected,tests={n:[t['before'],t['after'],t['n'],t['lost']] for n,t in tests.items()})),flush=True)

if __name__=='__main__':main()
