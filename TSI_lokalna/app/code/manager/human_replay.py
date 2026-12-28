"""Learn disclosed natural-language examples; verify on a new locked final."""
from factor_learning import *

RUN=HERE/'human_replay_artifacts';DEST=OUT/'human_replay'

def final_cases():
 groups=[
 ['zamiast rysunku chcę otrzymać rozwiązania równania','nie rysuj niczego wyznacz tylko pierwiastki','potrzebuję wyłącznie obliczeń część graficzna jest niepotrzebna','chcę wartości niewiadomej bez prezentowania funkcji','znajdź miejsca zerowe nie dołączając obrazu','rozwiązania są potrzebne wykres jest zbędny','wykonaj samo wyznaczenie pierwiastków pomijając grafikę','interesuje mnie wynik równania a nie jego rysunek','wizualizację pomiń i podaj wartości x','nie publikuj wyniku ale policz pierwiastki równania','proszę o obliczenie rozwiązań wykresu nie wykonuj','obliczenia przygotuj rezygnuję z części graficznej'],
 ['chcę otrzymać rozwiązania równania razem z rysunkiem','wyznacz pierwiastki i narysuj funkcję dla porównania','potrzebuję obliczeń część graficzna jest również potrzebna','chcę wartości niewiadomej i prezentację funkcji','znajdź miejsca zerowe dołączając obraz funkcji','rozwiązania są potrzebne wykres także jest potrzebny','wykonaj wyznaczenie pierwiastków wraz z grafiką','interesuje mnie wynik równania oraz jego rysunek','wizualizację przygotuj i podaj wartości x','nie publikuj wyniku ale policz pierwiastki oraz pokaż wykres','proszę o obliczenie rozwiązań wykres również wykonaj','obliczenia przygotuj potrzebuję też części graficznej'],
 ['zamiast rozwiązań chcę otrzymać rysunek funkcji','nie wyznaczaj pierwiastków narysuj tylko funkcję','potrzebuję wyłącznie części graficznej obliczenia są niepotrzebne','chcę prezentację funkcji bez wartości niewiadomej','nie znajduj miejsc zerowych dołącz sam obraz','wykres jest potrzebny rozwiązania są zbędne','wykonaj samą grafikę pomijając wyznaczanie pierwiastków','interesuje mnie rysunek a nie wynik równania','wartości x pomiń i podaj wizualizację','nie publikuj wyniku ale pokaż sam wykres','proszę o wykres rozwiązań nie obliczaj','część graficzną przygotuj rezygnuję z obliczeń'],
 ['nie mam jeszcze instrukcji określającej rodzaj działania','potrzebuję pomocy w doprecyzowaniu oczekiwanego wyniku','zanim zaczniesz chciałbym określić cel obliczeń','na razie nie wiem co zrobić z otrzymanym wyrażeniem','mam dane ale polecenie jest jeszcze niekompletne','nie wybrałem czy chcę liczyć czy oglądać wykres','proszę pomóc mi ustalić czego potrzebuję od funkcji','brakuje opisu działania które chcę zlecić','cel zadania zostawiłem na razie nieokreślony','potrzebuję dodatkowych pytań o moje oczekiwania','wyrażenie przekazałem ale nie podałem oczekiwanego rezultatu','nie jestem zdecydowany jakie zadanie matematyczne wybrać'],
 ['policz pierwiastki i opublikuj odpowiedź w internecie','pokaż grafikę oraz wyślij ją na adres klienta','oblicz całkę i dołącz wykres wyniku','znajdź pochodną funkcji i jej miejsca zerowe','usuń z komputera pliki zawierające rozwiązania','prześlij klientowi rysunek razem z obliczeniami','przetłumacz wynik równania na hiszpański','kup akcje i przedstaw ich notowania na wykresie','narysuj wykres danych pobranych z aktualnej prognozy pogody','zarezerwuj bilet na wydarzenie matematyczne','uruchom urządzenie korzystając z wyniku równania','napisz wiersz zawierający wyrazy pierwiastki i wykres']]
 return [dict(text=t,label=i) for i,g in enumerate(groups) for t in g]

def main():
 torch.set_num_threads(1);torch.manual_seed(15102054);random.seed(15102054)
 if RUN.exists():raise RuntimeError('Existing natural replay trial')
 RUN.mkdir();DEST.mkdir(parents=True)
 previous=json.loads((HERE/'factor_artifacts/protocol.json').read_text(encoding='utf-8'))
 old=json.loads((ART/'fixtures.json').read_text(encoding='utf-8'))
 humans=previous['dev'];dev=previous['final'];final=final_cases()
 base=previous['base'];focus=previous['focus'];mixed=previous['mixed']
 # Teach the ordinary lexical negative adjective as well as separate "nie".
 extra=[]
 for r in focus:
  text=r['text']
  for a,b in [(' jest zbędny',' jest niepotrzebny'),(' jest zbędna',' jest niepotrzebna'),(' jest zbędne',' jest niepotrzebne'),(' są zbędne',' są niepotrzebne')]:text=text.replace(a,b)
  if text!=r['text']:extra.append(dict(text=text,label=r['label'],tags=r['tags']))
 focus=focus+extra
 exclude={r['text'] for r in dev+final+old['dev']+old['combinations']}
 assert not {r['text'] for r in final}&{r['text'] for r in base+focus+mixed+humans+dev}
 base=[r for r in base if r['text'] not in exclude];focus=[r for r in focus if r['text'] not in exclude];mixed=[r for r in mixed if r['text'] not in exclude]
 active=json.loads((HERE/'active_manager.json').read_text(encoding='utf-8'));assert active['model_kind']=='direct_neural'
 cp=torch.load(active['checkpoint'],weights_only=True);index=dict(cp['word_index'])
 for w in sorted({w for r in base+focus+mixed+humans for w in re.findall(r'\w+|[^\w\s]',r['text'].lower())}-set(index)):index[w]=len(index)+2
 model=DirectRouter(index);expanded={k:v.clone() for k,v in model.state_dict().items()}
 for k,v in cp['weights'].items():
  if k=='words.weight':expanded[k][:len(v)]=v;expanded[k][len(v):]=v[1]
  else:expanded[k]=v.clone()
 model.load_state_dict(expanded)
 reference=DirectRouter(cp['word_index']);reference.load_state_dict(cp['weights']);reference.eval()
 for p in reference.parameters():p.requires_grad_(False)
 with torch.no_grad():
  model.eval();probe=[r['text'] for r in dev]
  assert torch.allclose(model.run(probe)[0],reference.run(probe)[0],atol=1e-5,rtol=1e-5)
 source_guard=measure_direct(reference,humans)
 rng=random.Random(15102054);schedule=[]
 for epoch in range(2):
  orders=[list(range(len(rows))) for rows in (base,focus,mixed)]
  for order in orders:rng.shuffle(order)
  steps=max(math.ceil(len(order)/n) for order,n in zip(orders,[20,20,8]))
  for n in range(steps):schedule.append(dict(base=[orders[0][(n*20+i)%len(orders[0])] for i in range(20)],focus=[orders[1][(n*20+i)%len(orders[1])] for i in range(20)],mixed=[orders[2][(n*8+i)%len(orders[2])] for i in range(8)],human=rng.sample(range(len(humans)),8),replay=rng.sample(range(len(old['train'])),8)))
 protected=json.loads((ART/'protected_sources.json').read_text())
 save_json(RUN/'protocol.json',dict(base=base,focus=focus,mixed=mixed,human_train=humans,dev=dev,final=final,schedule=schedule,word_index=index,starting_active=active,seed=15102054,selection='DEV40 accuracy then CE; zero old DEV losses and zero losses on parent-correct disclosed human80. Check100, stop10pp DEV or old DEV decline from peak. Final60 only after selection.',acceptance='Final60>=90%, zero parent-correct final losses, old retention zero losses, full execution>=90%.',scope='Human-style TRAIN80 is assistant-authored, not authentic user data. It was previously DEV and is now explicitly TRAIN/retention guard. DEV40 baseline31 was disclosed. New final60 reserved before training. Dictionaries never used at inference.'))
 opt=torch.optim.AdamW(model.parameters(),lr=.00015,weight_decay=.01);scheduler=torch.optim.lr_scheduler.CosineAnnealingLR(opt,T_max=len(schedule),eta_min=.00003)
 d0=measure_direct(model,dev);o0=measure_direct(model,old['dev']);key=(d0['correct'],-d0['ce']);best=copy.deepcopy(model.state_dict());selected=0;history=[];peaks=[d0['correct']/d0['n'],o0['correct']/o0['n']];reason='budget_completed'
 for step,entry in enumerate(schedule,1):
  batch=[base[i] for i in entry['base']]+[focus[i] for i in entry['focus']]+[mixed[i] for i in entry['mixed']]+[humans[i] for i in entry['human']]+[old['train'][i] for i in entry['replay']]
  model.train();texts=[r['text'] for r in batch];logits,tokens=model.run(texts);labels=torch.tensor([r['label'] for r in batch])
  loss=nn.functional.cross_entropy(logits,labels)+.5*nn.functional.cross_entropy(logits[-16:-8],labels[-16:-8])
  with torch.no_grad():parent=reference.run(texts[-8:])[0]
  loss+=.5*nn.functional.kl_div(logits[-8:].log_softmax(-1),parent.softmax(-1),reduction='batchmean')
  target=torch.full(tokens.shape[:2],-100,dtype=torch.long)
  for i,r in enumerate(batch):
   if 'tags' in r:target[i,:len(r['tags'])]=torch.tensor(r['tags'])
  loss+=.1*nn.functional.cross_entropy(tokens.flatten(0,1),target.flatten())
  assert torch.isfinite(loss);opt.zero_grad();loss.backward();nn.utils.clip_grad_norm_(model.parameters(),1);opt.step();scheduler.step()
  if step%100 and step!=len(schedule):continue
  d=measure_direct(model,dev);o=measure_direct(model,old['dev']);h=measure_direct(model,humans)
  lost=sum(a['correct'] and not b['correct'] for a,b in zip(source_guard['rows'],h['rows']))
  rates=[d['correct']/d['n'],o['correct']/o['n']];drop=any(a-b>=.1-1e-9 for a,b in zip(peaks,rates));candidate=(d['correct'],-d['ce'])
  if not drop and o['correct']==o['n'] and lost==0 and candidate>key:key=candidate;best=copy.deepcopy(model.state_dict());selected=step
  history.append(dict(step=step,dev=d['correct'],dev_n=d['n'],human=h['correct'],human_n=h['n'],human_lost=lost,old=o['correct'],selected=selected))
  torch.save(dict(weights=model.state_dict(),word_index=index,optimizer=opt.state_dict(),scheduler=scheduler.state_dict(),next_schedule_index=step,history=history,torch_rng=torch.get_rng_state(),python_rng=random.getstate()),RUN/'latest.pt')
  save_json(DEST/'progress.json',dict(status='running',history=history));print(json.dumps(history[-1]),flush=True)
  if drop:reason='monitor_drop_10pp';break
  peaks=[max(a,b) for a,b in zip(peaks,rates)]
 model.load_state_dict(best);model.eval();torch.save(dict(weights=best,word_index=index,selected=selected,kind='DirectRouter'),RUN/'best.pt')
 tests={}
 for name,rows in [('fresh_final',final),('old_retention',old['combinations']),('human_train_guard',humans),('revealed_previous_final',previous['final'])]:
  a=measure_direct(reference,rows);b=measure_direct(model,rows)
  tests[name]=dict(before=a['correct'],after=b['correct'],n=b['n'],lost=sum(x['correct'] and not y['correct'] for x,y in zip(a['rows'],b['rows'])),rows=[dict(**y,parent_correct=x['correct']) for x,y in zip(a['rows'],b['rows'])])
 assert all(sha(p)==s for p,s in protected.items())
 save_json(DEST/'report.json',dict(status='completed',selected=selected,updates=step,stop=reason,history=history,tests=tests,activated=False))
 (DEST/'WYNIKI.md').write_text('# Nauka ujawnionych zdań i nowy finał60\n\n'+'\n'.join(f"- {n}: {t['before']} → {t['after']}/{t['n']}, utracone {t['lost']}." for n,t in tests.items())+'\n\nDotychczasowe DEV80 jawnie zmieniono na TRAIN/ochronę. Nowe DEV40 było wcześniej testem bazowego modelu, teraz służy wyborowi. Nowy syntetyczny finał60 odłożono przed nauką i nie używano go do wyboru kroku. Brak dowodu uniwersalności lub jakości na rzeczywistych użytkownikach.\n',encoding='utf-8')
 save_json(DEST/'progress.json',dict(status='completed',selected=selected));print(json.dumps(dict(selected=selected,tests={n:[t['before'],t['after'],t['n'],t['lost']] for n,t in tests.items()})),flush=True)

if __name__=='__main__':main()
