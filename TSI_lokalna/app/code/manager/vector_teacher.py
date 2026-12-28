"""Parser teaches signed action vectors; neural-only evaluation."""
from trial import *
from controlled_intent import parse_intent
from scope_learning import data
import copy

RUN=HERE/'vector_teacher_artifacts'
DEST=OUT/'vector_teacher'

class Student(TaskRouter):
 def __init__(self):
  super().__init__(256);self.vector_head=nn.Linear(512,6)
 def both(self,x,l):
  packed=nn.utils.rnn.pack_padded_sequence(x,l,batch_first=True,enforce_sorted=False)
  _,h=self.context(packed);z=torch.cat([h[-2],h[-1]],-1)
  return self.output(z),self.vector_head(z).reshape(-1,2,3)

def main():
 torch.set_num_threads(1);torch.manual_seed(15102046)
 if RUN.exists():raise RuntimeError('Refuse overwrite')
 RUN.mkdir();DEST.mkdir(parents=True)
 old=json.loads((ART/'fixtures.json').read_text(encoding='utf-8'))
 source=HERE/'compositional_consolidation_artifacts/candidate.pt'
 initial=Student();initial.load_state_dict(torch.load(source,weights_only=True)['weights'],strict=False)
 enc=FrozenFeatures(TSISystem().reasoning.base.model)
 generated=data()['train'];train=[];rejected=[]
 for r in generated:
  teacher=parse_intent(r['text'])
  if teacher['action_target_valid'] and teacher['intent']==LABELS[r['label']]:
   train.append(dict(text=r['text'],label=r['label'],vector=teacher['action_vector']))
  else:rejected.append(dict(text=r['text'],expected=LABELS[r['label']],teacher=teacher))
 assert train and len({r['label'] for r in train})==3
 # DEV is a revealed diagnostic, not an independent final.
 dev=[dict(text=r['text'],label=LABELS.index(r['expected'])) for r in json.loads((OUT/'meaning_audit/report.json').read_text(encoding='utf-8'))['language']['negation_pairs']['rows']]
 final=[]
 for s,p in [('pierwiastki równania','wykres funkcji'),('rozwiązania równania','rysunek funkcji'),('wartości x','grafikę funkcji'),('zera funkcji','krzywą funkcji')]:
  for t,y in [(f'{s} są celem tego zlecenia; {p} pomiń',0),(f'{s} są celem tego zlecenia; {p} także przygotuj',1),(f'{s} pomiń; {p} jest celem tego zlecenia',2),(f'proszę uzyskać {s}; nie dołączaj elementu: {p}',0),(f'proszę uzyskać {s}; dołącz również element: {p}',1),(f'nie szukaj elementu: {s}; proszę uzyskać {p}',2)]:final.append(dict(text=t,label=y))
 assert not {r['text'] for r in train}&{r['text'] for r in final+dev}
 rng=random.Random(15102046);batches=[rng.sample(train,32)+rng.sample(old['train'],32) for _ in range(300)]
 protected=json.loads((ART/'protected_sources.json').read_text())
 save_json(RUN/'protocol.json',dict(train=train,rejected=rejected,dev=dev,final=final,batches=batches,budget=300,parent_sha=sha(source),teacher_sha=sha(HERE/'controlled_intent.py'),selection='Maximise revealed DEV accuracy then CE, only with zero old DEV losses. Stop 10pp drop old DEV or revealed DEV baseline/peak every25.',teacher_filter='Parser accepted only when it agrees with independently generated intent label. Signed vectors from parser. Unknown is 0, prohibition -1, positive +1; categorical targets 0,1,2 after adding 1.',scope='Synthetic assistant-authored corpus. Final wording reserved before training, distinct construction family from this training. One seed; no universal language claim.',ablation='Same initialization and saved batches. Additional vector head CE weight 0.5 only in teacher arm. Neural intent head alone used at inference.'))
 results={}
 for mode in ('without_vector_teacher','with_vector_teacher'):
  model=copy.deepcopy(initial);opt=torch.optim.AdamW(model.parameters(),lr=.0001,weight_decay=0)
  base=evaluate(model,enc,old['dev']);d0=evaluate(model,enc,dev)
  best=copy.deepcopy(model.state_dict());key=(d0['correct'],-d0['ce']);selected=0;history=[]
  peaks=[base['correct']/base['n'],d0['correct']/d0['n']];reason='budget_completed'
  for step,batch in enumerate(batches,1):
   model.train();x,l=enc.batch([r['text'] for r in batch]);logits,vectors=model.both(x,l)
   labels=torch.tensor([r['label'] for r in batch]);loss=nn.functional.cross_entropy(logits,labels)
   with torch.no_grad():teacher_logits=initial(x,l)
   loss+=nn.functional.kl_div(logits[32:].log_softmax(-1),teacher_logits[32:].softmax(-1),reduction='batchmean')
   if mode=='with_vector_teacher':
    targets=torch.tensor([r['vector'] for r in batch[:32]])+1
    loss+=.5*nn.functional.cross_entropy(vectors[:32].reshape(-1,3),targets.reshape(-1))
   assert torch.isfinite(loss);opt.zero_grad();loss.backward();nn.utils.clip_grad_norm_(model.parameters(),1);opt.step()
   if step%25:continue
   model.eval();o=evaluate(model,enc,old['dev']);d=evaluate(model,enc,dev)
   lost=sum(a['correct'] and not b['correct'] for a,b in zip(base['rows'],o['rows']))
   rates=[o['correct']/o['n'],d['correct']/d['n']];drop=any(a-b>=.10-1e-9 for a,b in zip(peaks,rates))
   k=(d['correct'],-d['ce'])
   if not drop and lost==0 and k>key:best=copy.deepcopy(model.state_dict());key=k;selected=step
   history.append(dict(step=step,dev=d['correct'],dev_n=d['n'],old=o['correct'],old_lost=lost,selected=selected))
   print(json.dumps(dict(mode=mode,**history[-1])),flush=True)
   save_json(DEST/'progress.json',dict(status='running',mode=mode,history=history))
   if drop:reason='monitor_drop_10pp';break
   peaks=[max(a,b) for a,b in zip(peaks,rates)]
  model.load_state_dict(best);model.eval();torch.save(dict(weights=best,step=selected,kind='Student'),RUN/(mode+'.pt'))
  tests={}
  for name,rows in [('reserved_final',final),('old_retention',old['combinations'])]:
   a=evaluate(initial,enc,rows);b=evaluate(model,enc,rows)
   tests[name]=dict(before=a['correct'],after=b['correct'],n=b['n'],lost=sum(x['correct'] and not y['correct'] for x,y in zip(a['rows'],b['rows'])),rows=b['rows'])
  results[mode]=dict(updates=step,stop=reason,selected=selected,history=history,tests=tests)
  save_json(DEST/'report.json',dict(results=results,training_rows=len(train),rejected_rows=len(rejected),activated=False))
 assert all(sha(p)==s for p,s in protected.items())
 lines=[]
 for mode,r in results.items():
  f=r['tests']['reserved_final'];o=r['tests']['old_retention']
  lines.append(f"- {mode}: test {f['before']} → {f['after']}/{f['n']}; utracone {f['lost']}; zachowanie wcześniejszych zadań {o['after']}/{o['n']} (utracone {o['lost']}); wybrano krok {r['selected']}; wykonano {r['updates']} ({r['stop']}).")
 (DEST/'WYNIKI.md').write_text('# Nauczyciel wektorowy\n\n'+f'Uruchomiono dwie porównywalne pętle. Do nauki dopuszczono {len(train)} poleceń, odrzucono {len(rejected)} odpowiedzi nauczyciela niezgodnych z etykietą generatora lub niejednoznacznych.\n\n'+'\n'.join(lines)+'\n\nParser dostarczał wektory tylko w treningu. Wyniki dotyczą samodzielnej klasyfikacji przez sieć. Test końcowy 24 zdań ustalono przed treningiem; jest syntetyczny i mały. DEV miał tylko 4 ujawnione przykłady, więc wybór jest ograniczony. Jedno ziarno losowe. Aktywny TSI i chronione pliki bez zmian. Nie wdrożono kandydata.\n',encoding='utf-8')
 save_json(DEST/'progress.json',dict(status='completed',activated=False))
 print(json.dumps({m:dict(selected=r['selected'],updates=r['updates'],scores={k:[t['before'],t['after'],t['n'],t['lost']] for k,t in r['tests'].items()}) for m,r in results.items()}),flush=True)

if __name__=='__main__':main()
