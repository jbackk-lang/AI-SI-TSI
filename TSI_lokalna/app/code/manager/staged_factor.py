"""Train new factor readouts before cautiously unfreezing a mature backbone."""
from factor_learning import *

RUN=HERE/'staged_factor_artifacts';DEST=OUT/'staged_factor'

class StagedFactorRouter(FactorRouter):
 def __init__(self,word_index):
  super().__init__(word_index)
  self.slot_attention=nn.Linear(192,2)
  self.slot_correction=nn.Sequential(nn.Linear(389,64),nn.Tanh(),nn.Linear(64,2))
  nn.init.zeros_(self.slot_attention.weight);nn.init.zeros_(self.slot_attention.bias)
  nn.init.zeros_(self.slot_correction[-1].weight);nn.init.zeros_(self.slot_correction[-1].bias)
 def components(self,texts):
  seq,valid,lengths=self.encode(texts);original,tags=self.readout(seq,valid,lengths)
  att=self.status_attention(seq).squeeze(-1).masked_fill(~valid,-1e4).softmax(-1)
  status=torch.stack([original[:,:3].logsumexp(-1),original[:,3],original[:,4]],-1)+self.status_correction((seq*att[:,:,None]).sum(1))
  pool=tags.log_softmax(-1).masked_fill(~valid[:,:,None],-1e4).logsumexp(1)-lengths.float().log()[:,None]
  weights=self.slot_attention(seq).transpose(1,2).masked_fill(~valid[:,None,:],-1e4).softmax(-1)
  slots=(weights@seq).flatten(1)
  actions=torch.stack([original[:,1]-original[:,2],original[:,1]-original[:,0]],-1)+self.slot_correction(torch.cat([pool,slots],-1))
  joint=torch.stack([actions[:,0],actions.sum(-1),actions[:,1]],-1)
  return torch.cat([status[:,0:1]+joint.log_softmax(-1),status[:,1:]],-1),tags,status,actions

def main():
 torch.set_num_threads(1);torch.manual_seed(15102053);random.seed(15102053)
 if RUN.exists():raise RuntimeError('Existing staged run')
 RUN.mkdir();DEST.mkdir(parents=True)
 old=json.loads((ART/'fixtures.json').read_text(encoding='utf-8'))
 previous=json.loads((HERE/'factor_artifacts/protocol.json').read_text(encoding='utf-8'))
 base=previous['base'];focus=previous['focus'];mixed=previous['mixed'];dev=previous['dev'];scope_dev=previous['focus_dev']
 # The preceding trial never selected a changed model. Its baseline-only
 # final is retained as the fixed test; do not sample a more favourable one.
 final=previous['final']
 active=json.loads((HERE/'active_manager.json').read_text(encoding='utf-8'));assert active['model_kind']=='direct_neural'
 cp=torch.load(active['checkpoint'],weights_only=True);index=dict(previous['word_index'])
 model=StagedFactorRouter(index);expanded={k:v.clone() for k,v in model.state_dict().items()}
 for k,v in cp['weights'].items():
  if k=='words.weight':expanded[k][:len(v)]=v;expanded[k][len(v):]=v[1]
  else:expanded[k]=v.clone()
 model.load_state_dict(expanded)
 reference=DirectRouter(cp['word_index']);reference.load_state_dict(cp['weights']);reference.eval()
 for p in reference.parameters():p.requires_grad_(False)
 head_prefixes=('status_attention.','status_correction.','slot_attention.','slot_correction.')
 backbone=[p for n,p in model.named_parameters() if not n.startswith(head_prefixes)]
 heads=[p for n,p in model.named_parameters() if n.startswith(head_prefixes)]
 for p in backbone:p.requires_grad_(False)
 with torch.no_grad():
  model.eval();texts=[r['text'] for r in dev]
  assert torch.allclose(model.run(texts)[0],reference.run(texts)[0],atol=1e-4,rtol=1e-5)
 rng=random.Random(15102053);schedule=[]
 for epoch in range(2):
  orders=[list(range(len(rows))) for rows in (base,focus,mixed)]
  for order in orders:rng.shuffle(order)
  steps=max(math.ceil(len(order)/n) for order,n in zip(orders,[20,20,8]))
  for n in range(steps):schedule.append(dict(base=[orders[0][(n*20+i)%len(orders[0])] for i in range(20)],focus=[orders[1][(n*20+i)%len(orders[1])] for i in range(20)],mixed=[orders[2][(n*8+i)%len(orders[2])] for i in range(8)],replay=rng.sample(range(len(old['train'])),16)))
 protected=json.loads((ART/'protected_sources.json').read_text())
 save_json(RUN/'protocol.json',dict(base=base,focus=focus,mixed=mixed,dev=dev,focus_dev=scope_dev,final=final,schedule=schedule,word_index=index,starting_active=active,seed=15102053,stages='First600: original backbone frozen, new status/action attention heads only; later backbone lr1e-5 and heads lr2e-4. No action BCE shock; intent CE plus0.3 status CE and old replay KL.',selection='Human DEV then scope DEV then CE; old DEV240 required. Stop10pp drop; every100. Fixed prior baseline-only final reused without changing sentences; no trained candidate has yet been tested on it.',acceptance='>=90 percent fixed final, no parent-correct losses, old retention zero losses, full execution>=90 percent.',scope='Synthetic bounded benchmark. Baseline final accuracy31/40 was disclosed; not a completely blind new benchmark. Independent confirmation is still required before broad claims.'))
 opt=torch.optim.AdamW([{'params':heads,'lr':.0005},{'params':backbone,'lr':0}],weight_decay=.01)
 d0=measure_direct(model,dev);f0=measure_direct(model,scope_dev);o0=measure_direct(model,old['dev'])
 key=(d0['correct'],f0['correct'],-d0['ce']-f0['ce']);best=copy.deepcopy(model.state_dict());selected=0;history=[];reason='budget_completed';peaks=[d0['correct']/d0['n'],o0['correct']/o0['n']]
 for step,entry in enumerate(schedule,1):
  if step==601:
   for p in backbone:p.requires_grad_(True)
   opt.param_groups[0]['lr']=.0002;opt.param_groups[1]['lr']=.00001
  batch=[base[i] for i in entry['base']]+[focus[i] for i in entry['focus']]+[mixed[i] for i in entry['mixed']]+[old['train'][i] for i in entry['replay']]
  model.train();texts=[r['text'] for r in batch];logits,tokens,status,actions=model.components(texts);labels=torch.tensor([r['label'] for r in batch])
  loss=nn.functional.cross_entropy(logits,labels)+.3*nn.functional.cross_entropy(status,torch.where(labels<3,0,labels-2))
  with torch.no_grad():parent=reference.run(texts[-16:])[0]
  loss+=nn.functional.kl_div(logits[-16:].log_softmax(-1),parent.softmax(-1),reduction='batchmean')
  if step>600:
   target=torch.full(tokens.shape[:2],-100,dtype=torch.long)
   for i,r in enumerate(batch):
    if 'tags' in r:target[i,:len(r['tags'])]=torch.tensor(r['tags'])
   loss+=.1*nn.functional.cross_entropy(tokens.flatten(0,1),target.flatten())
  assert torch.isfinite(loss);opt.zero_grad();loss.backward();nn.utils.clip_grad_norm_(model.parameters(),1);opt.step()
  if step%100 and step!=len(schedule):continue
  d=measure_direct(model,dev);f=measure_direct(model,scope_dev);o=measure_direct(model,old['dev'])
  rates=[d['correct']/d['n'],o['correct']/o['n']];drop=any(a-b>=.1-1e-9 for a,b in zip(peaks,rates));candidate=(d['correct'],f['correct'],-d['ce']-f['ce'])
  if not drop and o['correct']==o['n'] and candidate>key:key=candidate;best=copy.deepcopy(model.state_dict());selected=step
  history.append(dict(step=step,stage='heads' if step<=600 else 'gentle_joint',dev=d['correct'],dev_n=d['n'],scope=f['correct'],old=o['correct'],selected=selected))
  torch.save(dict(weights=model.state_dict(),word_index=index,optimizer=opt.state_dict(),next_schedule_index=step,history=history,torch_rng=torch.get_rng_state(),python_rng=random.getstate()),RUN/'latest.pt')
  save_json(DEST/'progress.json',dict(status='running',history=history));print(json.dumps(history[-1]),flush=True)
  if drop:reason='monitor_drop_10pp';break
  peaks=[max(a,b) for a,b in zip(peaks,rates)]
 model.load_state_dict(best);model.eval();torch.save(dict(weights=best,word_index=index,selected=selected,kind='StagedFactorRouter'),RUN/'best.pt')
 tests={}
 for name,rows in [('fresh_final',final),('old_retention',old['combinations'])]:
  a=measure_direct(reference,rows);b=measure_direct(model,rows)
  tests[name]=dict(before=a['correct'],after=b['correct'],n=b['n'],lost=sum(x['correct'] and not y['correct'] for x,y in zip(a['rows'],b['rows'])),rows=[dict(**y,parent_correct=x['correct']) for x,y in zip(a['rows'],b['rows'])])
 assert all(sha(p)==s for p,s in protected.items())
 save_json(DEST/'report.json',dict(status='completed',selected=selected,updates=step,stop=reason,history=history,tests=tests,activated=False))
 (DEST/'WYNIKI.md').write_text('# Etapowe uczenie wyjść\n\n'+'\n'.join(f"- {n}: {t['before']} → {t['after']}/{t['n']}, utracone {t['lost']}." for n,t in tests.items())+'\n\nWykorzystano stały finał z poprzedniej próby, w której nie wybrano zmienionego modelu. Wynik bazowy31/40 był znany; nie jest to całkowicie ślepy nowy benchmark. Najpierw zamrożono rdzeń i uczono nowe wyjścia, potem delikatnie dostrajano całość. Brak automatycznej aktywacji przed sprawdzeniem integracji.\n',encoding='utf-8')
 save_json(DEST/'progress.json',dict(status='completed',selected=selected));print(json.dumps(dict(selected=selected,tests={n:[t['before'],t['after'],t['n'],t['lost']] for n,t in tests.items()})),flush=True)

if __name__=='__main__':main()
