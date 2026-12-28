"""Matched ablation of token-level action and negation supervision."""
from trial import *
import copy

RUN=HERE/'scope_learning_artifacts'
RESULT=OUT/'scope_learning'

class ScopeRouter(TaskRouter):
 def __init__(self):
  super().__init__(256)
  self.action_token=nn.Linear(512,3)
  self.polarity_token=nn.Linear(512,2)
 def details(self,x,l):
  p=nn.utils.rnn.pack_padded_sequence(x,l,batch_first=True,enforce_sorted=False)
  packed,h=self.context(p)
  seq,_=nn.utils.rnn.pad_packed_sequence(packed,batch_first=True,total_length=x.shape[1])
  return self.output(torch.cat([h[-2],h[-1]],-1)),self.action_token(seq),self.polarity_token(seq)

def annotated(parts,label,family):
 text='';actions=[];polarity=[]
 for phrase,action,negative in parts:
  text+=(' ' if text else '')+phrase
  n=len(re.findall(r'\w+|[^\w\s]',phrase.lower()))
  actions += [action]*n;polarity += [negative if action else -100]*n
 return dict(text=text,label=label,family=family,action=actions,polarity=polarity)

def data():
 solves=['rozwiązania równania','pierwiastki równania','miejsca zerowe funkcji','wartości x','zera funkcji','rozwiązanie równania']
 plots=['wykres funkcji','rysunek funkcji','grafikę funkcji','obraz funkcji','krzywą funkcji','graficzny przebieg funkcji']
 templates={
 'train': [('chcę','ale nie chcę'),('potrzebuję','ale nie potrzebuję'),('proszę o','bez'),('interesuje mnie','a nie'),('pokaż','pomiń')],
 'dev':[('na tym etapie wybieram','rezygnuję z')],
 'final':[('w odpowiedzi uwzględnij','w odpowiedzi pomiń'),('moim ostatecznym wyborem jest','wykluczam')],
 }
 result={}
 for split,forms in templates.items():
  rows=[]
  for family,(positive,negative) in enumerate(forms):
   for s in solves:
    for p in plots:
     for label in range(3):
      sa,pa=(label!=2),(label!=0)
      for reverse in (False,True):
       parts=[(positive if sa else negative,0,0),(s,1,int(not sa)),('oraz' if sa and pa else 'natomiast',0,0),(positive if pa else negative,0,0),(p,2,int(not pa))]
       if reverse:parts=parts[3:]+[('natomiast',0,0)]+parts[:2]
       rows.append(annotated(parts,label,f'{split}_{family}'))
  result[split]=rows
 assert not {r['text'] for r in result['train']}&{r['text'] for r in result['dev']+result['final']}
 return result

def main():
 torch.set_num_threads(1);torch.manual_seed(15102045)
 if RUN.exists():raise RuntimeError('Existing experiment; refuse overwrite')
 RUN.mkdir();RESULT.mkdir(parents=True)
 datasets=data();old=json.loads((ART/'fixtures.json').read_text(encoding='utf-8'))
 parent=HERE/'compositional_consolidation_artifacts/candidate.pt'
 cp=torch.load(parent,weights_only=True,map_location='cpu')
 initial=ScopeRouter();initial.load_state_dict(cp['weights'],strict=False)
 enc=FrozenFeatures(TSISystem().reasoning.base.model)
 protected=json.loads((ART/'protected_sources.json').read_text())
 rng=random.Random(15102045)
 batches=[rng.sample(datasets['train'],32)+rng.sample(old['train'],32) for _ in range(250)]
 save_json(RUN/'protocol.json',dict(data=datasets,batches=batches,parent_sha=sha(parent),budget=250,seed=15102045,selection='Best DEV accuracy then CE among checkpoints with zero losses on old DEV; final used only after selection.',stop='10 percentage point drop in DEV or old DEV from baseline/peak; checks every25.',scope='Synthetic grammatically varied Polish; entire new experiment construction families held out. Not authentic user corpus, not necessarily construction-unseen across all historical studies. Final is never training/selection.',ablation='Identical initial weights, batches, optimizer, budget. Only auxiliary token losses differ. Token labels used in training only; inference is the neural GRU classifier.'))
 all_results={}
 for mode in ['classification_only','scope_supervision']:
  model=copy.deepcopy(initial);opt=torch.optim.AdamW(model.parameters(),lr=.0002,weight_decay=0)
  base_old=evaluate(model,enc,old['dev']);base_dev=evaluate(model,enc,datasets['dev'])
  best=copy.deepcopy(model.state_dict());best_step=0;key=(base_dev['correct'],-base_dev['ce'])
  peaks=[base_dev['correct']/base_dev['n'],base_old['correct']/base_old['n']];history=[];reason='budget_completed'
  for step,batch in enumerate(batches,1):
   model.train();x,l=enc.batch([r['text'] for r in batch]);y=torch.tensor([r['label'] for r in batch])
   logits,action,polarity=model.details(x,l)
   loss=nn.functional.cross_entropy(logits,y)
   with torch.no_grad():teacher=initial(x,l)
   loss+=nn.functional.kl_div(logits[32:].log_softmax(-1),teacher[32:].softmax(-1),reduction='batchmean')
   if mode=='scope_supervision':
    a=torch.full(x.shape[:2],-100,dtype=torch.long);p=a.clone()
    for i,r in enumerate(batch[:32]):
     a[i,:len(r['action'])]=torch.tensor(r['action']);p[i,:len(r['polarity'])]=torch.tensor(r['polarity'])
    loss+=.5*nn.functional.cross_entropy(action.flatten(0,1),a.flatten())+.5*nn.functional.cross_entropy(polarity.flatten(0,1),p.flatten())
   assert torch.isfinite(loss)
   opt.zero_grad();loss.backward();nn.utils.clip_grad_norm_(model.parameters(),1.);opt.step()
   if step%25:continue
   model.eval();d=evaluate(model,enc,datasets['dev']);o=evaluate(model,enc,old['dev'])
   lost=sum(a['correct'] and not b['correct'] for a,b in zip(base_old['rows'],o['rows']))
   rates=[d['correct']/d['n'],o['correct']/o['n']];drop=any(a-b>=.1-1e-9 for a,b in zip(peaks,rates))
   newkey=(d['correct'],-d['ce'])
   if not drop and lost==0 and newkey>key:key=newkey;best=copy.deepcopy(model.state_dict());best_step=step
   history.append(dict(step=step,dev_correct=d['correct'],dev_n=d['n'],old_correct=o['correct'],old_lost=lost,selected=best_step))
   print(json.dumps(dict(mode=mode,**history[-1])),flush=True)
   save_json(RESULT/'progress.json',dict(mode=mode,history=history))
   if drop:reason='monitor_drop_10pp';break
   peaks=[max(a,b) for a,b in zip(peaks,rates)]
  model.load_state_dict(best);model.eval();torch.save(dict(weights=best,selected_step=best_step,model_kind='ScopeRouter'),RUN/(mode+'.pt'))
  tests={}
  for name,rows in [('held_constructions',datasets['final']),('old_retention',old['combinations'])]:
   before=evaluate(initial,enc,rows);after=evaluate(model,enc,rows)
   tests[name]=dict(before=before['correct'],after=after['correct'],n=after['n'],lost=sum(a['correct'] and not b['correct'] for a,b in zip(before['rows'],after['rows'])),rows=after['rows'])
  all_results[mode]=dict(updates=step,stop=reason,selected_step=best_step,history=history,tests=tests)
  save_json(RESULT/'report.json',all_results)
 assert all(sha(p)==s for p,s in protected.items())
 lines=[]
 for mode,r in all_results.items():
  t=r['tests']['held_constructions'];o=r['tests']['old_retention']
  lines.append(f"- {mode}: nowe konstrukcje {t['before']} → {t['after']}/{t['n']}, utracone wcześniej poprawne {t['lost']}; wcześniejsze zadania {o['after']}/{o['n']}, utracone {o['lost']}; wybrany krok {r['selected_step']}, wykonane {r['updates']}.")
 (RESULT/'WYNIKI.md').write_text('# Uczenie zakresu przeczeń\n\n'+'\n'.join(lines)+'\n\nPorównanie ma identyczny punkt startowy i partie danych; wariant scope_supervision otrzymuje dodatkowo etykiety działania i przeczenia dla tokenów. Żadne reguły parsera nie są używane podczas przewidywania. Rodziny konstrukcji końcowych wyłączono z nauki i wyboru kroku w tym eksperymencie. Dane są syntetyczne, część sposobów wyrażania mogła występować w starszych eksperymentach; wynik nie dowodzi ogólnego rozumienia języka. Jedno ziarno losowe. Aktywny TSI i chronione źródła bez zmian.\n',encoding='utf-8')
 print(json.dumps({k:{'selected':v['selected_step'],'tests':{t:{q:z[q] for q in ['before','after','n','lost']} for t,z in v['tests'].items()}} for k,v in all_results.items()}),flush=True)

if __name__=='__main__':main()
