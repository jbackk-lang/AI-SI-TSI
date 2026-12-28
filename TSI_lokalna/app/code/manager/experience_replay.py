"""Explicitly replay correct disclosed experience; learn postverbal scope."""
from retention_consolidation import *

RUN=HERE/'experience_artifacts';DEST=OUT/'experience'

def postverbal_data():
 solves=[('pierwiastków równania','pierwiastki równania'),('rozwiązań równania','rozwiązania równania'),('obliczenia pierwiastków','obliczenie pierwiastków'),('wyznaczenia wartości x','wyznaczenie wartości x')]
 plots=[('wykresu','wykres'),('grafiki funkcji','grafikę funkcji'),('rysunku funkcji','rysunek funkcji'),('części graficznej','część graficzną')]
 sv=[('podaj','nie podawaj'),('wyznacz','nie wyznaczaj'),('przygotuj','nie przygotowuj')]
 pv=[('wykonaj','nie wykonuj'),('pokaż','nie pokazuj'),('przygotuj','nie przygotowuj')]
 rows=[]
 def clause(gen,acc,verbs,on,position,axis):
  positive,negative=verbs;noun=acc if on else gen;verb=positive if on else negative;tag=1+2*axis+int(not on)
  parts=[(verb,0),(noun,tag)] if position==0 else [(noun,tag),(verb,0)]
  text=' '.join(p for p,t in parts);tags=[]
  for phrase,target in parts:tags += [target]*len(re.findall(r'\w+|[^\w\s]',phrase.lower()))
  return text,tags
 for sg,sa in solves:
  for pg,pa in plots:
   for sverb in sv:
    for pverb in pv:
     for spos in (0,1):
      for ppos in (0,1):
       for y in range(3):
        a=clause(sg,sa,sverb,y!=2,spos,0);b=clause(pg,pa,pverb,y!=0,ppos,1)
        for reverse in (False,True):
         first,second=(b,a) if reverse else (a,b)
         # Alternate punctuation; no semantic splitting at inference.
         connector=' ; ' if len(rows)%2 else ' '
         rows.append(dict(text=first[0]+connector+second[0],label=y,tags=first[1]+([0] if ';' in connector else [])+second[1]))
 for pg,pa in plots:
  for verb in ['przygotuj','wykonaj','zrób']:
   for connector in [' ; ',' ',' a następnie ']:
    for x in ['obliczenia','jakieś obliczenia','nieokreślone obliczenia']:
     rows.extend([dict(text=x+' '+verb+connector+'potrzebuję '+pg,label=3),dict(text=verb+' '+x+connector+'pokaż '+pa,label=3)])
    rows.extend([dict(text='obliczenie pierwiastków '+verb+connector+'potrzebuję '+pg,label=1),dict(text='obliczeń nie wykonuj'+connector+'pokaż '+pa,label=2)])
 return list({r['text']:r for r in rows}.values())

def main():
 torch.set_num_threads(1);torch.manual_seed(15102056);random.seed(15102056)
 if RUN.exists():raise RuntimeError('Existing experience run')
 RUN.mkdir();DEST.mkdir(parents=True)
 previous=json.loads((HERE/'retention_artifacts/protocol.json').read_text(encoding='utf-8'))
 prior_report=json.loads((OUT/'retention/report.json').read_text(encoding='utf-8'))
 assert prior_report['selected']==0,'Fixed final was already tested on a changed candidate; reserve a new final before continuing'
 old=json.loads((ART/'fixtures.json').read_text(encoding='utf-8'))
 dev=previous['dev'];final=previous['final'];base=previous['base'];mixed=previous['mixed']
 active=json.loads((HERE/'active_manager.json').read_text(encoding='utf-8'))
 cp=torch.load(active['checkpoint'],weights_only=True)
 reference=DirectRouter(cp['word_index']);reference.load_state_dict(cp['weights']);reference.eval()
 for p in reference.parameters():p.requires_grad_(False)
 source_dev=measure_direct(reference,dev)
 replay=previous['human_train']+[r for r,p in zip(dev,source_dev['rows']) if p['correct']]
 replay=list({r['text']:r for r in replay}.values())
 focus=previous['focus']+postverbal_data();exclude={r['text'] for r in dev+final+old['dev']+old['combinations']}
 focus=[r for r in focus if r['text'] not in exclude]
 assert not {r['text'] for r in final}&{r['text'] for r in base+focus+mixed+replay}
 warm=torch.load(HERE/'retention_artifacts/latest.pt',weights_only=True);index=dict(warm['word_index'])
 for w in sorted({w for r in base+focus+mixed+replay for w in re.findall(r'\w+|[^\w\s]',r['text'].lower())}-set(index)):index[w]=len(index)+2
 model=DirectRouter(index);expanded={k:v.clone() for k,v in model.state_dict().items()}
 for k,v in warm['weights'].items():
  if k=='words.weight':expanded[k][:len(v)]=v;expanded[k][len(v):]=v[1]
  else:expanded[k]=v.clone()
 model.load_state_dict(expanded)
 rng=random.Random(15102056);schedule=[]
 for epoch in range(2):
  orders=[list(range(len(rows))) for rows in (base,focus,mixed)]
  for order in orders:rng.shuffle(order)
  steps=max(math.ceil(len(order)/n) for order,n in zip(orders,[24,16,8]))
  for n in range(steps):schedule.append(dict(base=[orders[0][(n*24+i)%len(orders[0])] for i in range(24)],focus=[orders[1][(n*16+i)%len(orders[1])] for i in range(16)],mixed=[orders[2][(n*8+i)%len(orders[2])] for i in range(8)],experience=rng.sample(range(len(replay)),8),old=rng.sample(range(len(old['train'])),8)))
 protected=json.loads((ART/'protected_sources.json').read_text())
 save_json(RUN/'protocol.json',dict(base=base,focus=focus,mixed=mixed,experience_train=replay,dev=dev,final=final,schedule=schedule,word_index=index,starting_active=active,warm_sha=sha(HERE/'retention_artifacts/latest.pt'),seed=15102056,selection='Disclosed development/regression60 accuracy then CE; retain all parent-correct cases, experience and old DEV240. Every100; stop10pp DEV or old DEV drop. Early stop after3 checks of60/60, full experience and240/240.',acceptance='Fixed final60>=90%, zero parent-correct losses, old retention zero losses, execution>=90%, known gerund regression corrected. Equal final count can be accepted if known regression repaired and no old losses.',scope='Correct disclosed DEV cases are explicitly TRAIN/experience; not independent evidence. Previous fixed final saw only the unchanged baseline, no trained candidate. Same final reused, no cherry-picking a new one; baseline aggregate is known. Novel candidate assessed only after selection. Synthetic bounded intents, no universal/real-user claim.'))
 source_experience=measure_direct(reference,replay);opt=torch.optim.AdamW(model.parameters(),lr=.00005,weight_decay=.01);scheduler=torch.optim.lr_scheduler.CosineAnnealingLR(opt,T_max=len(schedule),eta_min=.00001)
 d0=measure_direct(model,dev);o0=measure_direct(model,old['dev']);peaks=[d0['correct']/d0['n'],o0['correct']/o0['n']]
 best=None;selected=0;key=(-1,float('-inf'));history=[];stable=0;reason='budget_completed'
 for step,entry in enumerate(schedule,1):
  batch=[base[i] for i in entry['base']]+[focus[i] for i in entry['focus']]+[mixed[i] for i in entry['mixed']]+[replay[i] for i in entry['experience']]+[old['train'][i] for i in entry['old']]
  texts=[r['text'] for r in batch];labels=torch.tensor([r['label'] for r in batch]);model.train();logits,tokens=model.run(texts)
  loss=nn.functional.cross_entropy(logits,labels)+nn.functional.cross_entropy(logits[-16:-8],labels[-16:-8])
  with torch.no_grad():parent=reference.run(texts)[0]
  mask=parent.argmax(-1)==labels
  if mask.any():loss+=nn.functional.kl_div(logits[mask].log_softmax(-1),parent[mask].softmax(-1),reduction='batchmean')
  target=torch.full(tokens.shape[:2],-100,dtype=torch.long)
  for i,r in enumerate(batch):
   if 'tags' in r:target[i,:len(r['tags'])]=torch.tensor(r['tags'])
  loss+=.1*nn.functional.cross_entropy(tokens.flatten(0,1),target.flatten())
  assert torch.isfinite(loss);opt.zero_grad();loss.backward();nn.utils.clip_grad_norm_(model.parameters(),1);opt.step();scheduler.step()
  if step%100 and step!=len(schedule):continue
  d=measure_direct(model,dev);o=measure_direct(model,old['dev']);e=measure_direct(model,replay)
  lost=sum(a['correct'] and not b['correct'] for a,b in zip(source_dev['rows'],d['rows']));lost_e=sum(a['correct'] and not b['correct'] for a,b in zip(source_experience['rows'],e['rows']))
  rates=[d['correct']/d['n'],o['correct']/o['n']];drop=any(a-b>=.1-1e-9 for a,b in zip(peaks,rates));candidate=(d['correct'],-d['ce'])
  if not drop and lost==0 and lost_e==0 and o['correct']==o['n'] and candidate>key:key=candidate;best=copy.deepcopy(model.state_dict());selected=step
  history.append(dict(step=step,dev=d['correct'],dev_n=d['n'],dev_lost=lost,experience=e['correct'],experience_n=e['n'],experience_lost=lost_e,old=o['correct'],selected=selected))
  torch.save(dict(weights=model.state_dict(),word_index=index,optimizer=opt.state_dict(),scheduler=scheduler.state_dict(),next_schedule_index=step,history=history,torch_rng=torch.get_rng_state(),python_rng=random.getstate()),RUN/'latest.pt')
  save_json(DEST/'progress.json',dict(status='running',history=history));print(json.dumps(history[-1]),flush=True)
  if drop:reason='monitor_drop_10pp';break
  peaks=[max(a,b) for a,b in zip(peaks,rates)]
  stable=stable+1 if d['correct']==d['n'] and e['correct']==e['n'] and o['correct']==o['n'] else 0
  if stable>=3:reason='all_regressions_stable_three_checks';break
 if best is None:
  save_json(DEST/'report.json',dict(status='no_eligible_candidate',history=history,updates=step,stop=reason));return
 model.load_state_dict(best);model.eval();torch.save(dict(weights=best,word_index=index,selected=selected,kind='DirectRouter'),RUN/'best.pt')
 tests={}
 for name,rows in [('fresh_final',final),('old_retention',old['combinations']),('experience_guard',replay),('adjudicated_disclosed_dev',dev)]:
  a=measure_direct(reference,rows);b=measure_direct(model,rows)
  tests[name]=dict(before=a['correct'],after=b['correct'],n=b['n'],lost=sum(x['correct'] and not y['correct'] for x,y in zip(a['rows'],b['rows'])),rows=[dict(**y,parent_correct=x['correct']) for x,y in zip(a['rows'],b['rows'])])
 regression=measure_direct(model,[dict(text='wykonaj samo wyznaczenie pierwiastków pomijając grafikę',label=0)])
 assert all(sha(p)==s for p,s in protected.items())
 save_json(DEST/'report.json',dict(status='completed',selected=selected,updates=step,stop=reason,history=history,tests=tests,known_regression_fixed=regression['correct']==1,activated=False))
 (DEST/'WYNIKI.md').write_text('# Pamięć poprawnych doświadczeń\n\n'+'\n'.join(f"- {n}: {t['before']} → {t['after']}/{t['n']}, utracone {t['lost']}." for n,t in tests.items())+f'\n\nZnana regresja naprawiona: {regression["correct"]==1}. Zbiór doświadczeń jest jawnym TRAIN, nie ślepym testem. Zachowano ten sam finał60, wcześniej oceniony tylko na niezmienionym rodzicu. Wynik bazowy był znany; żaden zmieniony kandydat nie był na nim wcześniej testowany. Nowy model wybrano wyłącznie według rozwoju/regresji. Syntetyczny, ograniczony zakres, bez dowodu uniwersalności.\n',encoding='utf-8')
 save_json(DEST/'progress.json',dict(status='completed',selected=selected));print(json.dumps(dict(selected=selected,regression_fixed=regression['correct']==1,tests={n:[t['before'],t['after'],t['n'],t['lost']] for n,t in tests.items()})),flush=True)

if __name__=='__main__':main()
