"""Neural token scope, pooled into an intent correction; paired ablation."""
from trial import *
import copy

RUN=HERE/'local_scope_artifacts';DEST=OUT/'local_scope'

def make_data():
 # Each family is an operator construction, rather than a random string split.
 forms={
 'train':[
  ('chcę {x}','nie chcę {x}'),('proszę o {x}','proszę pominąć {x}'),
  ('potrzebuję {x}','nie potrzebuję {x}'),('{x} pokaż','{x} pomiń'),
  ('uwzględnij {x}','wyklucz {x}'),('{x} uwzględnij','{x} wyklucz')],
 'dev':[('wybierz {x}','nie wybieraj {x}'),('{x} są potrzebne','{x} nie są potrzebne')],
 'final':[('w gotowej odpowiedzi umieść {x}','w gotowej odpowiedzi opuść {x}'),('{x} należy dostarczyć','{x} nie należy dostarczać')]
 }
 solves=['rozwiązania równania','pierwiastki równania','miejsca zerowe funkcji','wartości x']
 plots=['wykres funkcji','rysunek funkcji','grafikę funkcji','krzywą funkcji']
 result={}
 for split,templates in forms.items():
  rows=[]
  for fi,(pos,neg) in enumerate(templates):
   for s in solves:
    for p in plots:
     for label in range(3):
      chunks=[]
      for phrase,axis,on in [(s,0,label!=2),(p,1,label!=0)]:
       template=pos if on else neg;before,after=template.split('{x}')
       words=lambda t:re.findall(r'\w+|[^\w\s]',t.lower())
       target=1+2*axis+int(not on)
       chunks.append((template.format(x=phrase),[0]*len(words(before))+[target]*len(words(phrase))+[0]*len(words(after))))
      for reverse in [False,True]:
       ordered=chunks[::-1] if reverse else chunks
       text=ordered[0][0]+' ; '+ordered[1][0]
       tags=ordered[0][1]+[0]+ordered[1][1]
       assert len(tags)==len(re.findall(r'\w+|[^\w\s]',text.lower()))
       rows.append(dict(text=text,label=label,tags=tags,family=f'{split}_{fi}'))
  result[split]=rows
 assert not {r['text'] for r in result['train']}&{r['text'] for r in result['dev']+result['final']}
 return result

class LocalScope(nn.Module):
 def __init__(self,teacher):
  super().__init__();self.teacher=copy.deepcopy(teacher).eval()
  for p in self.teacher.parameters():p.requires_grad_(False)
  self.local=nn.GRU(96,64,bidirectional=True,batch_first=True)
  self.tags=nn.Linear(128,5);self.correction=nn.Linear(133,5)
  nn.init.zeros_(self.correction.weight);nn.init.zeros_(self.correction.bias)
 def train(self,mode=True):
  super().train(mode);self.teacher.eval();return self
 def details(self,x,lengths):
  p=nn.utils.rnn.pack_padded_sequence(x,lengths,batch_first=True,enforce_sorted=False)
  packed,_=self.local(p);seq,_=nn.utils.rnn.pad_packed_sequence(packed,batch_first=True,total_length=x.shape[1])
  valid=torch.arange(x.shape[1])[None,:]<lengths[:,None]
  token=self.tags(seq)
  pool=token.masked_fill(~valid[:,:,None],-1e4).logsumexp(1)-lengths.float().log()[:,None]
  mean=(seq*valid[:,:,None]).sum(1)/lengths[:,None]
  with torch.no_grad():old=self.teacher(x,lengths)
  return old+self.correction(torch.cat([pool,mean],-1)),token,old
 def forward(self,x,l):return self.details(x,l)[0]

def tag_metrics(model,enc,rows):
 counts=dict(action_correct=0,action_n=0,polarity_correct=0,polarity_n=0,exact_sentence=0,n=len(rows))
 with torch.no_grad():
  for start in range(0,len(rows),64):
   part=rows[start:start+64];x,l=enc.batch([r['text'] for r in part]);pred=model.details(x,l)[1].argmax(-1)
   for r,p in zip(part,pred):
    truth=torch.tensor(r['tags']);p=p[:len(truth)];mask=truth>0
    a=torch.where(p>0,(p-1)//2+1,0);b=torch.where(truth>0,(truth-1)//2+1,0)
    counts['action_correct']+=int((a[mask]==b[mask]).sum());counts['action_n']+=int(mask.sum())
    counts['polarity_correct']+=int(((p[mask]>0)&((p[mask]-1)%2==(truth[mask]-1)%2)).sum());counts['polarity_n']+=int(mask.sum())
    counts['exact_sentence']+=int(torch.equal(p,truth))
 return counts

def main():
 torch.set_num_threads(1);torch.manual_seed(15102047)
 if RUN.exists():raise RuntimeError('Existing experiment')
 RUN.mkdir();DEST.mkdir(parents=True)
 datasets=make_data();old=json.loads((ART/'fixtures.json').read_text(encoding='utf-8'))
 source=HERE/'compositional_consolidation_artifacts/candidate.pt'
 teacher=TaskRouter(256);teacher.load_state_dict(torch.load(source,weights_only=True)['weights']);teacher.eval()
 model0=LocalScope(teacher);enc=FrozenFeatures(TSISystem().reasoning.base.model)
 protected=json.loads((ART/'protected_sources.json').read_text());rng=random.Random(15102047)
 batches=[rng.sample(datasets['train'],32)+rng.sample(old['train'],32) for _ in range(400)]
 protocol=dict(data=datasets,batches=batches,budget=400,seed=15102047,parent_sha=sha(source),model='Frozen previous TSI + trainable BiGRU64 token scope and pooled intent residual. No parser/rules at inference. Token labels from explicit synthetic construction.',selection='Highest DEV correct, then CE with zero old DEV losses. Every25 updates; stop 10pp decline DEV or old DEV from baseline/peak. Final excluded.',scope='Synthetic corpus; construction families separate within this experiment. Prior experiments may have used related constructions. One seed. Compare identical initial weights/batches with and without token supervision.')
 save_json(RUN/'protocol.json',protocol)
 results={}
 for mode in ['no_token_supervision','token_supervision']:
  m=copy.deepcopy(model0);parameters=[p for p in m.parameters() if p.requires_grad];opt=torch.optim.AdamW(parameters,lr=.001,weight_decay=0)
  base_old=evaluate(m,enc,old['dev']);base_dev=evaluate(m,enc,datasets['dev'])
  key=(base_dev['correct'],-base_dev['ce']);best=copy.deepcopy(m.state_dict());selected=0
  peaks=[base_old['correct']/base_old['n'],base_dev['correct']/base_dev['n']];history=[];reason='budget_completed'
  for step,batch in enumerate(batches,1):
   m.train();x,l=enc.batch([r['text'] for r in batch]);logits,tokens,parent=m.details(x,l)
   loss=nn.functional.cross_entropy(logits,torch.tensor([r['label'] for r in batch]))
   loss+=nn.functional.kl_div(logits[32:].log_softmax(-1),parent[32:].softmax(-1),reduction='batchmean')
   if mode=='token_supervision':
    targets=torch.full(x.shape[:2],-100,dtype=torch.long)
    for i,r in enumerate(batch[:32]):targets[i,:len(r['tags'])]=torch.tensor(r['tags'])
    loss+=nn.functional.cross_entropy(tokens.flatten(0,1),targets.flatten())
   assert torch.isfinite(loss);opt.zero_grad();loss.backward();nn.utils.clip_grad_norm_(parameters,1);opt.step()
   if step%25:continue
   m.eval();d=evaluate(m,enc,datasets['dev']);o=evaluate(m,enc,old['dev'])
   lost=sum(a['correct'] and not b['correct'] for a,b in zip(base_old['rows'],o['rows']))
   rates=[o['correct']/o['n'],d['correct']/d['n']];drop=any(a-b>=.1-1e-9 for a,b in zip(peaks,rates))
   k=(d['correct'],-d['ce'])
   if not drop and lost==0 and k>key:key=k;selected=step;best=copy.deepcopy(m.state_dict())
   history.append(dict(step=step,dev=d['correct'],dev_n=d['n'],old=o['correct'],old_lost=lost,selected=selected))
   save_json(DEST/'progress.json',dict(status='running',mode=mode,history=history));print(json.dumps(dict(mode=mode,**history[-1])),flush=True)
   if drop:reason='monitor_drop_10pp';break
   peaks=[max(a,b) for a,b in zip(peaks,rates)]
  m.load_state_dict(best);m.eval();torch.save(dict(weights=best,step=selected,kind='LocalScope'),RUN/(mode+'.pt'))
  tests={}
  for name,rows in [('held_family',datasets['final']),('old_retention',old['combinations'])]:
   before=evaluate(teacher,enc,rows);after=evaluate(m,enc,rows)
   tests[name]=dict(before=before['correct'],after=after['correct'],n=after['n'],lost=sum(a['correct'] and not b['correct'] for a,b in zip(before['rows'],after['rows'])),rows=after['rows'])
  results[mode]=dict(updates=step,stop=reason,selected=selected,history=history,tests=tests,tags_train=tag_metrics(m,enc,datasets['train']),tags_final=tag_metrics(m,enc,datasets['final']))
  assert all(torch.equal(v,teacher.state_dict()[k]) for k,v in m.teacher.state_dict().items())
  save_json(DEST/'report.json',dict(results=results,activated=False))
 assert all(sha(p)==s for p,s in protected.items())
 lines=[]
 for mode,r in results.items():
  t=r['tests']['held_family'];o=r['tests']['old_retention'];z=r['tags_final']
  lines.append(f"- {mode}: nowe rodziny {t['before']} → {t['after']}/{t['n']} (utracone {t['lost']}); wcześniejsze {o['after']}/{o['n']} (utracone {o['lost']}); krok {r['selected']}; wykonano {r['updates']} ({r['stop']}). Działanie przy słowach: {z['action_correct']}/{z['action_n']}; znak: {z['polarity_correct']}/{z['polarity_n']}.")
 (DEST/'WYNIKI.md').write_text('# Lokalne uczenie działania i przeczenia\n\n'+'\n'.join(lines)+'\n\nIdentyczne partie i inicjalizacja, różni się dodatkowy nadzór nad oznaczeniami słów. Wynik końcowy mierzy klasyfikator neuronowy bez parsera. Syntetyczne rodziny zdań są rozdzielone w tym eksperymencie; to nie dowód ogólnego rozumienia polskiego. Jedno ziarno. Zamrożony poprzedni model i chronione źródła pozostają identyczne. Nie podmieniono aktywnego TSI.\n',encoding='utf-8')
 save_json(DEST/'progress.json',dict(status='completed',activated=False))
 print(json.dumps({mode:dict(selected=r['selected'],updates=r['updates'],tests={n:[t['before'],t['after'],t['n'],t['lost']] for n,t in r['tests'].items()},tags=r['tags_final']) for mode,r in results.items()}),flush=True)

if __name__=='__main__':main()
