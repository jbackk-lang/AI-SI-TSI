"""Continue deployed neural manager; matched confidence calibration study."""
from representation_study import *

RUN=HERE/'calibrated_artifacts';DEST=OUT/'calibrated'

class CalibratedStudent(RepresentationStudent):
 def __init__(self,teacher,memory,temperature):
  super().__init__(teacher,memory,'scratch');self.temperature=temperature
 def run(self,texts,encoder):
  logits,tokens,parent=super().run(texts,encoder)
  return logits-parent+parent/self.temperature,tokens,parent/self.temperature

def fresh():
 groups=[
 ['z równania wypisz wartości niewiadomej i zakończ na tym zadanie','interesują mnie wyłącznie liczby spełniające równanie','wylicz pierwiastki lecz część graficzną pozostaw niewykonaną','wynik ma zawierać zera funkcji bez jej wizualizacji','rysunek jest zbędny potrzebuję obliczonych rozwiązań','nie przedstawiaj krzywej znajdź jedynie rozwiązania','możesz pominąć rysowanie ale wyznacz wartości x','rozwiąż zadane równanie rezygnując z wykresu'],
 ['z równania wypisz wartości niewiadomej i dodaj wykres funkcji','interesują mnie liczby spełniające równanie oraz ich graficzne przedstawienie','wylicz pierwiastki a część graficzną także wykonaj','wynik ma zawierać zera funkcji wraz z jej wizualizacją','rysunek jest potrzebny razem z obliczonymi rozwiązaniami','przedstaw krzywą a do tego znajdź rozwiązania','oprócz rysowania wyznacz też wartości x','rozwiąż zadane równanie uzupełniając wynik wykresem'],
 ['zamiast wyliczania wartości niewiadomej wykonaj tylko wykres funkcji','interesuje mnie jedynie graficzne przedstawienie funkcji','pierwiastków nie wyliczaj wykonaj tylko część graficzną','wynik ma zawierać wizualizację funkcji bez jej zer','obliczone rozwiązania są zbędne potrzebuję rysunku','przedstaw jedynie krzywą nie znajduj rozwiązań','możesz pominąć wartości x ale narysuj funkcję','wykonaj wykres zadanej funkcji rezygnując z rozwiązywania równania'],
 ['mam dane ale jeszcze nie określiłem oczekiwanego wyniku','zacznijmy od ustalenia co w ogóle chcę otrzymać','nie jestem zdecydowany jakie działanie wybrać dla wyrażenia','potrzebuję pomocy w sformułowaniu mojego polecenia','nie podałem ani celu ani rodzaju obliczenia','moje zadanie nie ma jeszcze sprecyzowanego celu','proszę dopytać jaki wynik chcę otrzymać','wyrażenie mam gotowe ale polecenia jeszcze nie'],
 ['oblicz trzecią pochodną i wyślij ją mailem','kup akcje spółki której ceny pokazuje wykres','usuń katalog zawierający stare wykresy','oblicz całkę potrójną dla podanej funkcji','narysuj wykres aktualnych notowań gazu z sieci','przetłumacz rozwiązanie zadania na norweski','rozwiąż równanie różniczkowe trzeciego rzędu z warunkami brzegowymi','prześlij gotowy obrazek klientowi przez pocztę']]
 return [dict(text=t,label=i) for i,g in enumerate(groups) for t in g]

def main():
 torch.set_num_threads(1);torch.manual_seed(15102049)
 if RUN.exists() and any(RUN.iterdir()):raise RuntimeError('Existing experiment')
 RUN.mkdir(exist_ok=True);DEST.mkdir(parents=True,exist_ok=True)
 active=json.loads((HERE/'active_manager.json').read_text(encoding='utf-8'));source=Path(active['checkpoint'])
 assert sha(source)==active['sha256']
 old=json.loads((ART/'fixtures.json').read_text(encoding='utf-8'))
 prior=json.loads((HERE/'compositional_artifacts/contract.json').read_text(encoding='utf-8'))
 dev=json.loads((HERE/'consolidation_artifacts/protocol.json').read_text(encoding='utf-8'))['tests']+json.loads((HERE/'compositional_consolidation_artifacts/protocol.json').read_text(encoding='utf-8'))['tests']
 final=fresh();forbidden={r['text'] for r in dev+final+old['dev']+old['combinations']}
 # Historical language finals below are now explicitly disclosed TRAIN.
 raw=prior['train']+prior['final']+make_data()['train']+make_data()['dev']+make_data()['final']+final_cases()
 mapping={};conflicts=set()
 for r in raw:
  if r['text'] in forbidden:continue
  if r['text'] in mapping and mapping[r['text']]['label']!=r['label']:conflicts.add(r['text'])
  mapping[r['text']]=dict(text=r['text'],label=r['label'],**({'tags':r['tags']} if 'tags' in r else {}))
 train=[r for t,r in mapping.items() if t not in conflicts];groups=[[r for r in train if r['label']==i] for i in range(5)]
 assert all(groups)
 assert not {r['text'] for r in final}&{r['text'] for r in raw+dev+old['train']}
 rng=random.Random(15102049);batches=[sum([rng.sample(g,min(8,len(g))) for g in groups],[])+rng.sample(old['train'],24) for _ in range(600)]
 teacher=TaskRouter(256);memory=TSISystem().reasoning.base.model;enc=FrozenFeatures(memory)
 cp=torch.load(source,weights_only=True);reference=RepresentationStudent(teacher,memory,'scratch');reference.load_state_dict(cp['weights']);reference.eval()
 for p in reference.parameters():p.requires_grad_(False)
 protected=json.loads((ART/'protected_sources.json').read_text())
 save_json(RUN/'protocol.json',dict(source=str(source),source_sha=sha(source),temperatures=[1,8],train=train,conflicting_rows_removed=len(conflicts),dev=dev,final=final,batches=batches,budget=600,selection='Best revealed human DEV count then CE among zero old DEV losses. Final40 after selection of both arms. Stop 10pp drop old DEV or human DEV baseline/peak every50.',scope='Synthetic assistant-written 40-case final, all five labels. Historical finals deliberately reused as TRAIN and cannot be independent evidence. No authentic user corpus. Temperature scaling preserves initial argmax, changes confidence and training conditioning.',acceptance='Deployment only if fresh final accuracy improves over currently active parent and old retention has no losses. Reliable broad language claim requires >=90 percent final and zero parent-correct final losses; not inferred from aggregate gain.'))
 results={};models={}
 for temperature in (1,8):
  m=CalibratedStudent(teacher,memory,temperature);m.load_state_dict(cp['weights'])
  with torch.no_grad():m.correction.weight.div_(temperature);m.correction.bias.div_(temperature)
  texts=[r['text'] for r in dev]
  with torch.no_grad():assert torch.allclose(m.run(texts,enc)[0],reference.run(texts,enc)[0]/temperature,atol=1e-4,rtol=1e-5)
  parameters=[p for p in m.parameters() if p.requires_grad];opt=torch.optim.AdamW(parameters,lr=.0003,weight_decay=0)
  old0=measure(m,enc,old['dev']);d0=measure(m,enc,dev)
  key=(d0['correct'],-d0['ce']);best=copy.deepcopy(m.state_dict());selected=0;history=[];peaks=[old0['correct']/old0['n'],d0['correct']/d0['n']];reason='budget_completed'
  for step,batch in enumerate(batches,1):
   m.train();texts=[r['text'] for r in batch];logits,tokens,_=m.run(texts,enc)
   loss=nn.functional.cross_entropy(logits,torch.tensor([r['label'] for r in batch]))
   with torch.no_grad():target=reference.run(texts[-24:],enc)[0]/temperature
   loss+=nn.functional.kl_div(logits[-24:].log_softmax(-1),target.softmax(-1),reduction='batchmean')
   tagged=[i for i,r in enumerate(batch) if 'tags' in r]
   if tagged:
    targets=torch.full(tokens.shape[:2],-100,dtype=torch.long)
    for i in tagged:targets[i,:len(batch[i]['tags'])]=torch.tensor(batch[i]['tags'])
    loss+=.25*nn.functional.cross_entropy(tokens.flatten(0,1),targets.flatten())
   assert torch.isfinite(loss);opt.zero_grad();loss.backward();nn.utils.clip_grad_norm_(parameters,1);opt.step()
   if step%50:continue
   d=measure(m,enc,dev);o=measure(m,enc,old['dev']);lost=sum(a['correct'] and not b['correct'] for a,b in zip(old0['rows'],o['rows']))
   rates=[o['correct']/o['n'],d['correct']/d['n']];drop=any(a-b>=.10-1e-9 for a,b in zip(peaks,rates));k=(d['correct'],-d['ce'])
   if not drop and lost==0 and k>key:key=k;selected=step;best=copy.deepcopy(m.state_dict())
   history.append(dict(step=step,dev=d['correct'],dev_n=d['n'],old=o['correct'],old_lost=lost,selected=selected))
   print(json.dumps(dict(temperature=temperature,**history[-1])),flush=True);save_json(DEST/'progress.json',dict(status='running',temperature=temperature,history=history))
   if drop:reason='monitor_drop_10pp';break
   peaks=[max(a,b) for a,b in zip(peaks,rates)]
  m.load_state_dict(best);m.eval();models[temperature]=m
  torch.save(dict(weights=best,temperature=temperature,mode='scratch',selected=selected,kind='CalibratedStudent'),RUN/f'temperature_{temperature}.pt')
  results[str(temperature)]=dict(updates=step,stop=reason,selected=selected,history=history)
  save_json(DEST/'selection.json',results)
 for temperature,m in models.items():
  tests={}
  for name,rows in [('fresh_final',final),('old_retention',old['combinations'])]:
   a=measure(reference,enc,rows);b=measure(m,enc,rows)
   tests[name]=dict(before=a['correct'],after=b['correct'],n=b['n'],lost=sum(x['correct'] and not y['correct'] for x,y in zip(a['rows'],b['rows'])),rows=[dict(**y,parent_correct=x['correct'],parent_predicted=x['predicted']) for x,y in zip(a['rows'],b['rows'])])
  results[str(temperature)]['tests']=tests
 assert all(sha(p)==s for p,s in protected.items())
 save_json(DEST/'report.json',dict(results=results,active_parent=str(source),activated=False,protected_sources_unchanged=True))
 lines=['# Kontynuacja nauki i kalibracja','']
 for t,r in results.items():
  f=r['tests']['fresh_final'];o=r['tests']['old_retention']
  lines.append(f"- Temperatura {t}: nowe polecenia {f['before']} → {f['after']}/{f['n']}, utracone {f['lost']}; wcześniejsze {o['after']}/{o['n']}, utracone {o['lost']}; krok {r['selected']}, wykonane {r['updates']} ({r['stop']}).")
 lines+=['','Nowy test 40 zdań przygotowano przed nauką, obejmuje pięć celów. Jest syntetyczny, nie jest próbą rzeczywistych użytkowników. Poprzednie ujawnione finały stały się jawną częścią TRAIN. Wybór modeli nastąpił przed otwarciem nowego finału. Jedno ziarno losowe. Sam wzrost trafień nie potwierdza uniwersalności ani niezawodności. Aktywny menedżer pozostaje bez zmian do osobnego sprawdzenia integracji.']
 (DEST/'WYNIKI.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');save_json(DEST/'progress.json',dict(status='completed',activated=False))
 print(json.dumps({t:dict(selected=r['selected'],updates=r['updates'],tests={n:[v['before'],v['after'],v['n'],v['lost']] for n,v in r['tests'].items()}) for t,r in results.items()}),flush=True)

if __name__=='__main__':main()

