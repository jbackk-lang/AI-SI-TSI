"""Consolidate rare scope operators while distilling all correct old examples."""
from human_replay import *

RUN=HERE/'retention_artifacts';DEST=OUT/'retention'

def rare_scope_data():
 solves=[('pierwiastków równania','pierwiastki równania'),('rozwiązań równania','rozwiązania równania'),('wyznaczenia pierwiastków','wyznaczenie pierwiastków'),('obliczenia wartości x w równaniu','obliczenie wartości x w równaniu')]
 plots=[('wykresu funkcji','wykres funkcji'),('grafiki funkcji','grafikę funkcji'),('części graficznej','część graficzną'),('wizualizacji funkcji','wizualizację funkcji'),('przedstawienia graficznego funkcji','przedstawienie graficzne funkcji'),('narysowania funkcji','narysowanie funkcji')]
 rows=[]
 def add(parts,label):
  text=' '.join(p for p,t in parts);tags=[]
  for phrase,tag in parts:tags.extend([tag]*len(re.findall(r'\w+|[^\w\s]',phrase.lower())))
  for prefix in ['','proszę ','w tym zadaniu ','na początek ']:
   for suffix in ['',' i zapisz rezultat']:
    rows.append(dict(text=prefix+text+suffix,label=label,tags=[0]*len(re.findall(r'\w+|[^\w\s]',prefix.lower()))+tags+[0]*len(re.findall(r'\w+|[^\w\s]',suffix.lower()))))
 for sg,sa in solves:
  for pg,pa in plots:
   add([('wykonaj',0),(sa,1),('pomijając',0),(pa,4)],0)
   add([('wykonaj',0),(sa,1),('nie pomijając',0),(pg,3)],1)
   add([('wykonaj',0),(pa,3),('pomijając',0),(sa,2)],2)
   add([('wykonaj',0),(pa,3),('nie pomijając',0),(sg,1)],1)
   add([('przygotuj samo',0),(sa,1),('bez',0),(pg,4)],0)
   add([('przygotuj tylko',0),(pa,3),('bez',0),(sg,2)],2)
   add([('z',0),(pg,4),('rezygnuję ; potrzebuję',0),(sg,1)],0)
   add([('z',0),(pg,3),('nie rezygnuję ; potrzebuję',0),(sg,1)],1)
   add([('z',0),(sg,2),('rezygnuję ; potrzebuję',0),(pg,3)],2)
   add([('przygotuj',0),(pa,3),('; obliczeń nie potrzebuję',0)],2)
   add([('obliczenia są niepotrzebne ; przygotuj',0),(pa,3)],2)
   add([('potrzebuję obliczeń oraz',0),(pg,3)],3)
   add([('potrzebuję obliczenia pierwiastków równania oraz',1),(pg,3)],1)
   add([('nie potrzebuję',0),(pg,4),('; przygotuj obliczenia',0)],3)
 for text in ['wykonaj obliczenia','potrzebuję samych obliczeń','chcę obliczeń i wykresu ale nie sprecyzowałem obliczenia','nie wiem jakie obliczenie wybrać','zajmij się moimi obliczeniami bez sprecyzowanego celu']:
  add([(text,0)],3)
 return list({r['text']:r for r in rows}.values())

def final_cases():
 groups=[
 ['znajdź rozwiązania równania pomijając przedstawienie graficzne funkcji','nie pokazuj wykresu wyznacz wartości x spełniające równanie','potrzebuję obliczenia pierwiastków z wizualizacji rezygnuję','podaj pierwiastki a narysowanie funkcji pomiń','chcę wyłącznie wartości niewiadomej z równania bez rysunku','wyznacz zera funkcji część graficzna nie jest mi potrzebna','rozwiązanie równania jest celem zadania nie twórz wykresu','policz pierwiastki nie dodając obrazu graficznego funkcji','oblicz wartości x spełniające równanie wykresu nie potrzebuję','zrezygnuj z części graficznej i rozwiąż równanie','przygotuj samo wyznaczenie pierwiastków równania bez grafiki','nie wysyłaj odpowiedzi wyznacz jedynie pierwiastki'],
 ['znajdź rozwiązania równania nie pomijając przedstawienia graficznego funkcji','pokaż wykres i wyznacz wartości x spełniające równanie','potrzebuję obliczenia pierwiastków oraz wizualizacji','podaj pierwiastki a narysowanie funkcji także wykonaj','chcę wartości niewiadomej z równania razem z rysunkiem','wyznacz zera funkcji część graficzna też jest mi potrzebna','rozwiązanie równania i wykres są celem zadania','policz pierwiastki dodając obraz graficzny funkcji','oblicz wartości x spełniające równanie wykresu też potrzebuję','nie rezygnuj z części graficznej i rozwiąż równanie','przygotuj wyznaczenie pierwiastków równania wraz z grafiką','nie wysyłaj odpowiedzi wyznacz pierwiastki i narysuj wykres'],
 ['przygotuj przedstawienie graficzne funkcji pomijając pierwiastki','nie wyznaczaj wartości x spełniających równanie pokaż wykres','z obliczenia pierwiastków rezygnuję potrzebuję wizualizacji','narysuj funkcję a podawanie pierwiastków pomiń','chcę rysunku bez wyznaczania niewiadomej z równania','wykonaj część graficzną zera funkcji nie są mi potrzebne','wykres funkcji jest celem zadania nie rozwiązuj równania','przedstaw graficznie funkcję nie obliczając jej pierwiastków','wykresu potrzebuję wartości x spełniających równanie nie licz','zrezygnuj z rozwiązania równania i przygotuj część graficzną','przygotuj samą grafikę bez wyznaczenia pierwiastków równania','nie wysyłaj odpowiedzi narysuj jedynie wykres'],
 ['potrzebuję obliczeń ale ich rodzaju jeszcze nie określiłem','wykonaj obliczenia dla danych musimy dopiero sprecyzować jakie','proszę o obliczenia i wykres rodzaj obliczeń wymaga doprecyzowania','mam funkcję ale nie wskazałem oczekiwanego działania','zanim wybiorę działanie chciałbym ustalić cel','nie wiem jaki wynik ma być rezultatem tego zadania','potrzebuję pytań które pomogą sprecyzować polecenie','moje wyrażenie nie ma jeszcze określonego celu','chcę pomocy w ustaleniu zadania a nie podałem celu','nie przekazałem instrukcji co trzeba zrobić z funkcją','muszę dopiero wybrać między obliczeniami a wykresem','dane są przygotowane ale polecenie nie jest sprecyzowane'],
 ['nie licz pierwiastków oblicz całkę z funkcji','nie rysuj funkcji wyślij wiadomość klientowi','wyznacz pochodną podanego wyrażenia i przedstaw wynik','opublikuj wykres i rozwiązania na stronie internetowej','prześlij pocztą wyniki równania i rysunek funkcji','przetłumacz gotowe rozwiązanie wraz z komentarzem na niemiecki','usuń zapisany wykres z katalogu na dysku','oblicz całkę podwójną dla podanego wyrażenia','zarezerwuj bilet na konferencję i wyślij potwierdzenie','kup akcje na podstawie wykresu ich ceny','pobierz aktualne ceny energii i przedstaw je graficznie','steruj maszyną na podstawie rozwiązania równania']]
 return [dict(text=t,label=i) for i,g in enumerate(groups) for t in g]

def main():
 torch.set_num_threads(1);torch.manual_seed(15102055);random.seed(15102055)
 if RUN.exists():raise RuntimeError('Existing retention run')
 RUN.mkdir();DEST.mkdir(parents=True)
 previous=json.loads((HERE/'human_replay_artifacts/protocol.json').read_text(encoding='utf-8'))
 old=json.loads((ART/'fixtures.json').read_text(encoding='utf-8'));humans=previous['human_train']
 dev=json.loads((OUT/'human_replay/audited_disclosed_rows.json').read_text(encoding='utf-8'));final=final_cases()
 base=previous['base']+previous['dev'];focus=rare_scope_data();mixed=previous['mixed']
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
  model.eval();texts=[r['text'] for r in dev]
  assert torch.allclose(model.run(texts)[0],reference.run(texts)[0],atol=1e-5,rtol=1e-5)
 guard_dev=measure_direct(reference,dev);guard_human=measure_direct(reference,humans)
 rng=random.Random(15102055);schedule=[]
 for epoch in range(2):
  orders=[list(range(len(rows))) for rows in (base,focus,mixed)]
  for order in orders:rng.shuffle(order)
  steps=max(math.ceil(len(order)/n) for order,n in zip(orders,[24,16,8]))
  for n in range(steps):schedule.append(dict(base=[orders[0][(n*24+i)%len(orders[0])] for i in range(24)],focus=[orders[1][(n*16+i)%len(orders[1])] for i in range(16)],mixed=[orders[2][(n*8+i)%len(orders[2])] for i in range(8)],human=rng.sample(range(len(humans)),8),replay=rng.sample(range(len(old['train'])),8)))
 protected=json.loads((ART/'protected_sources.json').read_text())
 save_json(RUN/'protocol.json',dict(base=base,focus=focus,mixed=mixed,human_train=humans,dev=dev,final=final,schedule=schedule,word_index=index,starting_active=active,seed=15102055,selection='Adjudicated disclosed DEV60 accuracy then CE; zero losses on parent-correct DEV and human80 plus old DEV240 required. Check100; stop10pp DEV or old DEV decline. Fresh unambiguous final60 after selection only.',audit='Original previous score55/60 preserved. Four generic-calculation rows independently flagged ambiguous, including two originally correct rows. Adjudicated disclosed rows used only as DEV, never called a fresh independent benchmark.',acceptance='New final60>=90%, zero parent-correct final losses, old retention zero losses, full execution>=90%. Known gerund regression must be corrected in DEV. May deploy equal fresh accuracy if it corrects known regression with no old losses.',coverage='Every base, rare-scope and mixed row per epoch. Broad distillation on all parent-correct batch examples, not only old replay.',scope='Synthetic bounded five-intent mathematical manager; not universal language or authentic user data.'))
 opt=torch.optim.AdamW(model.parameters(),lr=.0001,weight_decay=.01);scheduler=torch.optim.lr_scheduler.CosineAnnealingLR(opt,T_max=len(schedule),eta_min=.00002)
 d0=measure_direct(model,dev);o0=measure_direct(model,old['dev']);key=(d0['correct'],-d0['ce']);best=copy.deepcopy(model.state_dict());selected=0;history=[];peaks=[d0['correct']/d0['n'],o0['correct']/o0['n']];reason='budget_completed'
 for step,entry in enumerate(schedule,1):
  batch=[base[i] for i in entry['base']]+[focus[i] for i in entry['focus']]+[mixed[i] for i in entry['mixed']]+[humans[i] for i in entry['human']]+[old['train'][i] for i in entry['replay']]
  texts=[r['text'] for r in batch];labels=torch.tensor([r['label'] for r in batch])
  model.train();logits,tokens=model.run(texts)
  loss=nn.functional.cross_entropy(logits,labels)+.5*nn.functional.cross_entropy(logits[-16:-8],labels[-16:-8])
  with torch.no_grad():parent=reference.run(texts)[0]
  correct=parent.argmax(-1)==labels
  if correct.any():loss+=nn.functional.kl_div(logits[correct].log_softmax(-1),parent[correct].softmax(-1),reduction='batchmean')
  target=torch.full(tokens.shape[:2],-100,dtype=torch.long)
  for i,r in enumerate(batch):
   if 'tags' in r:target[i,:len(r['tags'])]=torch.tensor(r['tags'])
  loss+=.15*nn.functional.cross_entropy(tokens.flatten(0,1),target.flatten())
  assert torch.isfinite(loss);opt.zero_grad();loss.backward();nn.utils.clip_grad_norm_(model.parameters(),1);opt.step();scheduler.step()
  if step%100 and step!=len(schedule):continue
  d=measure_direct(model,dev);o=measure_direct(model,old['dev']);h=measure_direct(model,humans)
  lost_d=sum(a['correct'] and not b['correct'] for a,b in zip(guard_dev['rows'],d['rows']));lost_h=sum(a['correct'] and not b['correct'] for a,b in zip(guard_human['rows'],h['rows']))
  rates=[d['correct']/d['n'],o['correct']/o['n']];drop=any(a-b>=.1-1e-9 for a,b in zip(peaks,rates));candidate=(d['correct'],-d['ce'])
  if not drop and o['correct']==o['n'] and lost_d==0 and lost_h==0 and candidate>key:key=candidate;best=copy.deepcopy(model.state_dict());selected=step
  history.append(dict(step=step,dev=d['correct'],dev_n=d['n'],dev_lost=lost_d,human=h['correct'],human_lost=lost_h,old=o['correct'],selected=selected))
  torch.save(dict(weights=model.state_dict(),word_index=index,optimizer=opt.state_dict(),scheduler=scheduler.state_dict(),next_schedule_index=step,history=history,torch_rng=torch.get_rng_state(),python_rng=random.getstate()),RUN/'latest.pt')
  save_json(DEST/'progress.json',dict(status='running',history=history));print(json.dumps(history[-1]),flush=True)
  if drop:reason='monitor_drop_10pp';break
  peaks=[max(a,b) for a,b in zip(peaks,rates)]
 model.load_state_dict(best);model.eval();torch.save(dict(weights=best,word_index=index,selected=selected,kind='DirectRouter'),RUN/'best.pt')
 tests={}
 for name,rows in [('fresh_final',final),('old_retention',old['combinations']),('human_train_guard',humans),('adjudicated_disclosed_dev',dev)]:
  a=measure_direct(reference,rows);b=measure_direct(model,rows)
  tests[name]=dict(before=a['correct'],after=b['correct'],n=b['n'],lost=sum(x['correct'] and not y['correct'] for x,y in zip(a['rows'],b['rows'])),rows=[dict(**y,parent_correct=x['correct']) for x,y in zip(a['rows'],b['rows'])])
 regression_text='wykonaj samo wyznaczenie pierwiastków pomijając grafikę'
 regression=measure_direct(model,[dict(text=regression_text,label=0)])
 assert all(sha(p)==s for p,s in protected.items())
 save_json(DEST/'report.json',dict(status='completed',selected=selected,updates=step,stop=reason,history=history,tests=tests,known_regression_fixed=regression['correct']==1,activated=False))
 (DEST/'WYNIKI.md').write_text('# Utrzymanie poprawnych decyzji i rzadkie przeczenia\n\n'+'\n'.join(f"- {n}: {t['before']} → {t['after']}/{t['n']}, utracone {t['lost']}." for n,t in tests.items())+f'\n\nNaprawiono konkretną regresję z pomijaniem grafiki: {regression["correct"]==1}. Stary wynik55/60 nie został zmieniony. Ujawnione i audytowane zdania są DEV; nowy finał60 z jednoznacznym celem odłożono przed treningiem. Brak dowodu uniwersalności.\n',encoding='utf-8')
 save_json(DEST/'progress.json',dict(status='completed',selected=selected));print(json.dumps(dict(selected=selected,regression_fixed=regression['correct']==1,tests={n:[t['before'],t['after'],t['n'],t['lost']] for n,t in tests.items()})),flush=True)

if __name__=='__main__':main()
