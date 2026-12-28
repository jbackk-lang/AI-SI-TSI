"""Repair observed scope errors using tagged counterfactual TRAIN pairs."""
from full_coverage import *

RUN=HERE/'scope_repair_artifacts';DEST=OUT/'scope_repair'

def focused_data():
 # Explicit inflections provide training supervision only, never inference.
 solves=[('rozwiązań równania','rozwiązania równania','rozwiązania równania','p'),('pierwiastków funkcji','pierwiastki funkcji','pierwiastki funkcji','p'),('zer funkcji','zera funkcji','zera funkcji','p'),('wartości niewiadomej','wartości niewiadomej','wartości niewiadomej','p'),('obliczenia pierwiastków','obliczenie pierwiastków','obliczenie pierwiastków','n'),('wyznaczenia wartości x','wyznaczenie wartości x','wyznaczenie wartości x','n'),('rozwiązania','rozwiązanie','rozwiązanie','n')]
 plots=[('wykresu funkcji','wykres funkcji','wykres funkcji','m'),('rysunku funkcji','rysunek funkcji','rysunek funkcji','m'),('grafiki funkcji','grafikę funkcji','grafika funkcji','f'),('krzywej funkcji','krzywą funkcji','krzywa funkcji','f'),('wizualizacji funkcji','wizualizację funkcji','wizualizacja funkcji','f'),('rysowania','rysowanie','rysowanie','n'),('obrazu graficznego funkcji','obraz graficzny funkcji','obraz graficzny funkcji','m')]
 def clause(forms,family,axis,on):
  gen,acc,nom,gender=forms
  needed={'p':'potrzebne','n':'potrzebne','m':'potrzebny','f':'potrzebna'}[gender];redundant={'p':'zbędne','n':'zbędne','m':'zbędny','f':'zbędna'}[gender];verb='są' if gender=='p' else 'jest'
  choices=[('potrzebuję {x}','nie potrzebuję {x}',gen),('proszę o {x}','proszę pominąć {x}',acc),('uwzględnij {x}','pomiń {x}',acc),('{x} '+verb+' '+needed,'{x} '+verb+' '+redundant,nom),('{x} przygotuj','{x} pomiń',acc),('chcę otrzymać {x}','nie chcę otrzymać {x}',acc if on else gen),('wynik ma zawierać {x}','wynik nie ma zawierać {x}',acc if on else gen),('dołącz {x}','nie dołączaj {x}',acc if on else gen)]
  positive,negative,noun=choices[family];template=positive if on else negative;before,after=template.split('{x}')
  count=lambda t:len(re.findall(r'\w+|[^\w\s]',t.lower()))
  return template.format(x=noun),[0]*count(before)+[1+2*axis+int(not on)]*count(noun)+[0]*count(after)
 train=[];dev=[]
 for s in solves:
  for p in plots:
   for si in range(8):
    for pi in range(8):
     for label in range(3):
      a=clause(s,si,0,label!=2);b=clause(p,pi,1,label!=0)
      for reverse in (False,True):
       first,second=(b,a) if reverse else (a,b)
       row=dict(text=first[0]+' ; '+second[0],label=label,tags=first[1]+[0]+second[1],family=f'{si}_{pi}')
       (dev if (si,pi) in [(3,6),(6,3)] else train).append(row)
 rng=random.Random(15102051);rng.shuffle(dev)
 return train,dev[:120]

def fresh_final():
 groups=[
 ['potrzebuję samych rozwiązań wykres nie jest mi potrzebny','pokaż wartości x i zrezygnuj z rysunku','pierwiastki są mi potrzebne grafikę możesz pominąć','wyznaczenie zer funkcji wystarczy nie twórz wykresu','zrób obliczenie pierwiastków bez tworzenia krzywej','podaj rozwiązanie wizualizacja nie jest wymagana','proszę wyznaczyć niewiadomą bez rysunku funkcji','wykres pomiń w odpowiedzi umieść rozwiązania'],
 ['potrzebuję rozwiązań i wykresu oba elementy są potrzebne','pokaż wartości x i dołącz rysunek','pierwiastki są mi potrzebne grafikę także przygotuj','wyznacz zera funkcji a następnie stwórz wykres','zrób obliczenie pierwiastków wraz z utworzeniem krzywej','podaj rozwiązanie wizualizacja także jest wymagana','proszę wyznaczyć niewiadomą i narysować funkcję','wykres przygotuj w odpowiedzi umieść również rozwiązania'],
 ['potrzebuję samego wykresu rozwiązania nie są mi potrzebne','pokaż rysunek i zrezygnuj z liczenia wartości x','grafika jest mi potrzebna pierwiastki możesz pominąć','przebieg funkcji wystarczy nie wyznaczaj zer','zrób krzywą funkcji bez obliczania pierwiastków','podaj wizualizację rozwiązanie nie jest wymagane','proszę narysować funkcję bez wyznaczania niewiadomej','rozwiązania pomiń w odpowiedzi umieść wykres'],
 ['mam dane i chciałbym dopiero ustalić czego potrzebuję','proszę pomóc wybrać rodzaj działania dla tego zadania','brakuje sprecyzowania oczekiwanego wyniku mojej pracy','jeszcze nie zdecydowałem co zlecić dla równania','nie umiem określić czy chcę obliczeń czy rysunku','chciałbym najpierw ustalić zakres mojego polecenia','mam wyrażenie natomiast nie mam jeszcze celu','proszę zapytać mnie jaki rezultat jest potrzebny'],
 ['oblicz całkę nieoznaczoną i przedstaw jej wynik','narysuj dzisiejszą temperaturę pobraną z internetu','wyślij wykres oraz rozwiązania do klienta pocztą','wyznacz pochodną trzeciego rzędu z podanego wyrażenia','usuń wszystkie pliki graficzne z katalogu roboczego','kup bilety na wykład z matematyki','przetłumacz obliczenia i komentarz na szwedzki','uruchom silnik zgodnie z podanym wzorem']]
 return [dict(text=t,label=i) for i,g in enumerate(groups) for t in g]

def main():
 torch.set_num_threads(1);torch.manual_seed(15102051);random.seed(15102051)
 if RUN.exists():raise RuntimeError('Existing repair; refuse overwrite')
 RUN.mkdir();DEST.mkdir(parents=True)
 prior=json.loads((HERE/'full_coverage_artifacts/protocol.json').read_text(encoding='utf-8'))
 old=json.loads((ART/'fixtures.json').read_text(encoding='utf-8'))
 active=json.loads((HERE/'active_manager.json').read_text(encoding='utf-8'));assert active['model_kind']=='direct_neural'
 source=Path(active['checkpoint']);assert sha(source)==active['sha256'];cp=torch.load(source,weights_only=True)
 focus,focus_dev=focused_data();final=fresh_final();dev=prior['dev']
 exclude={r['text'] for r in dev+focus_dev+final+old['dev']+old['combinations']}
 raw=prior['train']+prior['final'];assert not {r['text'] for r in final}&{r['text'] for r in raw+focus+dev}
 base=[r for r in raw if r['text'] not in exclude];focus=[r for r in focus if r['text'] not in exclude]
 index=dict(cp['word_index']);newwords=sorted({w for r in base+focus for w in re.findall(r'\w+|[^\w\s]',r['text'].lower())}-set(index))
 for w in newwords:index[w]=len(index)+2
 model=DirectRouter(index);state=cp['weights'];expanded={k:v.clone() for k,v in model.state_dict().items()}
 for k,v in state.items():
  if k=='words.weight':expanded[k][:len(v)]=v;expanded[k][len(v):]=v[1]
  else:expanded[k]=v.clone()
 model.load_state_dict(expanded)
 reference=DirectRouter(cp['word_index']);reference.load_state_dict(state);reference.eval()
 for p in reference.parameters():p.requires_grad_(False)
 with torch.no_grad():
  probe=[r['text'] for r in final+focus[:16]]
  model.eval();assert torch.allclose(model.run(probe)[0],reference.run(probe)[0],atol=1e-5,rtol=1e-5)
 rng=random.Random(15102051);schedule=[]
 for epoch in range(3):
  order=list(range(len(base)));special=list(range(len(focus)));rng.shuffle(order);rng.shuffle(special)
  steps=max(math.ceil(len(order)/24),math.ceil(len(special)/24))
  for n in range(steps):
   a=[order[(n*24+i)%len(order)] for i in range(24)];b=[special[(n*24+i)%len(special)] for i in range(24)]
   schedule.append(dict(epoch=epoch,base=a,focus=b,replay=rng.sample(range(len(old['train'])),16)))
 protected=json.loads((ART/'protected_sources.json').read_text())
 save_json(RUN/'protocol.json',dict(base=base,focus=focus,focus_dev=focus_dev,dev=dev,final=final,schedule=schedule,seed=15102051,starting_active=active,epochs=3,word_index=index,selection='Human DEV then held combination DEV then summed CE, old DEV 240/240 required. Check every200; stop 10pp decline human or old DEV from peak. Final after selection only.',coverage='Every base and focused row visited in every epoch; same 24/24 balance plus 16 old TRAIN replay.',acceptance='Fresh final >=90%, zero parent-correct final losses, old retention zero losses; full execution >=90%.',scope='Synthetic bounded Polish math intent; previously revealed final is now TRAIN. Dictionaries generate labels only, neural inference has no parser.'))
 opt=torch.optim.AdamW(model.parameters(),lr=.0003,weight_decay=.01);scheduler=torch.optim.lr_scheduler.CosineAnnealingLR(opt,T_max=len(schedule),eta_min=.00005)
 d0=measure_direct(model,dev);o0=measure_direct(model,old['dev']);f0=measure_direct(model,focus_dev)
 best=copy.deepcopy(model.state_dict());selected=0;key=(d0['correct'],f0['correct'],-d0['ce']-f0['ce']);peaks=[d0['correct']/d0['n'],o0['correct']/o0['n']];history=[];reason='budget_completed'
 for step,entry in enumerate(schedule,1):
  batch=[base[i] for i in entry['base']]+[focus[i] for i in entry['focus']]+[old['train'][i] for i in entry['replay']]
  model.train();texts=[r['text'] for r in batch];logits,tokens=model.run(texts)
  loss=nn.functional.cross_entropy(logits,torch.tensor([r['label'] for r in batch]))
  with torch.no_grad():parent=reference.run(texts[-16:])[0]
  loss+=.5*nn.functional.kl_div(logits[-16:].log_softmax(-1),parent.softmax(-1),reduction='batchmean')
  target=torch.full(tokens.shape[:2],-100,dtype=torch.long)
  for i,r in enumerate(batch):
   if 'tags' in r:target[i,:len(r['tags'])]=torch.tensor(r['tags'])
  loss+=.5*nn.functional.cross_entropy(tokens.flatten(0,1),target.flatten())
  assert torch.isfinite(loss);opt.zero_grad();loss.backward();nn.utils.clip_grad_norm_(model.parameters(),1);opt.step();scheduler.step()
  if step%200 and step!=len(schedule):continue
  d=measure_direct(model,dev);o=measure_direct(model,old['dev']);f=measure_direct(model,focus_dev)
  rates=[d['correct']/d['n'],o['correct']/o['n']];drop=any(a-b>=.1-1e-9 for a,b in zip(peaks,rates));candidate=(d['correct'],f['correct'],-d['ce']-f['ce'])
  if not drop and o['correct']==o['n'] and candidate>key:key=candidate;selected=step;best=copy.deepcopy(model.state_dict())
  history.append(dict(step=step,epoch=entry['epoch'],dev=d['correct'],dev_n=d['n'],scope_dev=f['correct'],scope_n=f['n'],old=o['correct'],old_n=o['n'],selected=selected))
  torch.save(dict(weights=model.state_dict(),word_index=index,optimizer=opt.state_dict(),scheduler=scheduler.state_dict(),next_schedule_index=step,torch_rng=torch.get_rng_state(),python_rng=random.getstate(),history=history),RUN/'latest.pt')
  save_json(DEST/'progress.json',dict(status='running',history=history));print(json.dumps(history[-1]),flush=True)
  if drop:reason='monitor_drop_10pp';break
  peaks=[max(a,b) for a,b in zip(peaks,rates)]
 model.load_state_dict(best);model.eval();torch.save(dict(weights=best,word_index=index,selected=selected,kind='DirectRouter'),RUN/'best.pt')
 tests={}
 for name,rows in [('fresh_final',final),('old_retention',old['combinations']),('revealed_previous_final',prior['final'])]:
  a=measure_direct(reference,rows);b=measure_direct(model,rows)
  tests[name]=dict(before=a['correct'],after=b['correct'],n=b['n'],lost=sum(x['correct'] and not y['correct'] for x,y in zip(a['rows'],b['rows'])),rows=[dict(**y,parent_correct=x['correct']) for x,y in zip(a['rows'],b['rows'])])
 assert all(sha(p)==s for p,s in protected.items())
 save_json(DEST/'report.json',dict(status='completed',updates=step,selected=selected,stop=reason,history=history,tests=tests,activated=False,protected_sources_unchanged=True))
 lines=['# Naprawa zakresu przeczenia','']
 for name,t in tests.items():lines.append(f"- {name}: {t['before']} → {t['after']}/{t['n']}; utracone {t['lost']}.")
 lines+=['',f'Wybrany krok {selected}, wykonano {step} aktualizacji ({reason}). Nowe kontrfaktyczne pary TRAIN oznaczają działanie i znak przy konkretnych słowach. Pełne pokrycie obu zbiorów w każdej epoce. Poprzedni finał jest teraz jawnym TRAIN, nie niezależnym dowodem. Nowy syntetyczny finał 40 poleceń pięciu klas został odłożony przed treningiem. Nie dowodzi to uniwersalności.']
 (DEST/'WYNIKI.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');save_json(DEST/'progress.json',dict(status='completed',selected=selected))
 print(json.dumps(dict(selected=selected,tests={n:[t['before'],t['after'],t['n'],t['lost']] for n,t in tests.items()})),flush=True)

if __name__=='__main__':main()
