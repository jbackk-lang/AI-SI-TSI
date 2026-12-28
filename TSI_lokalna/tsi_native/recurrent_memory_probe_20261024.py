"""Controlled neural generation probe of archived-style recurrent memory.

Adaptation, not a copy of the random historical generator: pool trained TSI
source representations; keep h1/h2 traces; append a frozen answer snapshot to
cross-attention. Topic/slot labels come from this harness, not a learned reader.
No answer lookup, changed weights, or deployed application changes.
"""
from pathlib import Path
import copy,hashlib,json,time,torch,sys
from ternary_readout_decoder import restore_readout
from timdr_echo_memory import EchoMemory
from unified_conversation import UnifiedConversation,fresh_state
from conversation_frame_reader import ConversationFrameReader
from source_role_groups import source_role_groups

W=Path(__file__).resolve().parent;CONTROL='--replay-control' in sys.argv
R=W/('recurrent-memory-replay-control-20261024' if CONTROL else 'recurrent-memory-probe-20261024');R.mkdir(exist_ok=True)
assert not (R/'result.json').exists(),'Keep prior results'
torch.set_num_threads(2);torch.manual_seed(241024)
P=W/'ternary-readout-20261024';record=json.loads((P/'result.json').read_text())
path=P/record['checkpoint'];assert hashlib.sha256(path.read_bytes()).hexdigest()==record['sha256']
runtime,guard=restore_readout(torch.load(path,map_location='cpu',weights_only=True))
source=runtime.encoders;decoder=runtime.decoder
conversation=UnifiedConversation(runtime,ConversationFrameReader(W/'language-foundation-20261024-v1/history-memory-2/reader.pt'),guard)
weights_before={n:hashlib.sha256(v.detach().cpu().contiguous().numpy().tobytes()).hexdigest() for n,v in decoder.state_dict().items()}

@torch.inference_mode()
def vector(text):
 prompt='Źródło [S2]: '+text
 tok=source._tokenizer;encoded=tok.encode(prompt)
 ids=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+encoded.ids+[tok.token_to_id('[ASSISTANT]')]
 groups=torch.tensor([source_role_groups(prompt,encoded)])
 previous=source.coupling_enabled;source.coupling_enabled=False
 try:
  h=[core.represent(torch.tensor([ids]),torch.tensor([len(ids)]),groups)[1] for core in source.cores]
  mask=(groups[0]==2)
  assert mask.any()
  return torch.stack([item[0,mask].mean(0) for item in h]).mean(0).clone()
 finally:source.coupling_enabled=previous

def state_and_memory(events,retention):
 state=fresh_state();memory=EchoMemory(decoder.context_width,retention);latest={}
 for topic,text in events:
  latest[topic]=text
  memory.observe(topic,'color',vector(text),text,'T')
  state['turns'].append(dict(user=text,assistant='Przyjąłem informację.'))
 state['relational']=[{'source':text} for text in latest.values()]
 return state,memory

cases=[]
for who,gen in [('Ewa','Ewy'),('Kuba','Kuby')]:
 blue=f'{who} ma niebieski plecak.';red=f'{who} ma czerwony plecak.'
 question=f'Jaki kolor ma plecak {gen}?'
 for kind,events,answer in [
  ('single',[(who,red)],f'Plecak {gen} jest czerwony.'),
  ('repeated',[(who,red)]*3,f'Plecak {gen} jest czerwony.'),
  ('topic_change',[(who,red),('Marek','Marek ma niebieski rower.')],f'Plecak {gen} jest czerwony.'),
  ('correction',[(who,blue)]*3+[(who,red)],f'Plecak {gen} jest czerwony.'),
  ('correction_rehearsed',[(who,blue)]*3+[(who,red)]*3,f'Plecak {gen} jest czerwony.')]:
  cases.append(dict(name=f'{who}:{kind}',kind=kind,events=events,question=question,expected=answer))
variants=[('baseline',.5),('source_replay',.5)] if CONTROL else [('baseline',.5),('echo_0.5',.5),('echo_0.8',.8)]
prior=json.loads((W/'recurrent-memory-probe-20261024/answers.json').read_text(encoding='utf-8')) if CONTROL else []
protocol=dict(model_sha256=record['sha256'],cases=cases,variants=[v for v,a in variants],
 adapted_not_exact_archived_code=True,source_representation='mean of source-tagged tokens from both trained encoders',
 recurrence='h1=a*h1+(1-a)*x; h2=a*h2+(1-a)*h1; scoped by harness-supplied topic/slot',
 output='two frozen recurrent tokens per source slot appended to decoder cross-attention',
 no_training=True,no_answer_lookup=True,production_changed=False)
(R/'protocol.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2),encoding='utf-8')
rows=[]
for case in cases:
 for variant,retention in variants:
  if CONTROL and variant=='baseline':
   row=copy.deepcopy(next(r for r in prior if r['case']==case['name'] and r['variant']=='baseline'))
   row['reused_baseline']=True;rows.append(row);continue
  state,memory=state_and_memory(case['events'],retention);before=copy.deepcopy(state)
  snapshot=memory.begin_answer();tokens=torch.stack([row[k] for row in snapshot.slots.values() for k in ('h1','h2')]).unsqueeze(0)
  if variant=='source_replay':
   latest=dict(case['events'])
   tokens=torch.stack([vector(text) for text in latest.values() for _ in range(2)]).unsqueeze(0)
  frozen=tokens.clone();calls=[0];handle=None
  def inject(module,args,kwargs):
   x,mem,padding=args
   assert torch.equal(tokens,frozen),'Recurrent snapshot changed during generation'
   calls[0]+=1
   return (x,torch.cat([mem,tokens.to(mem)],1),torch.cat([padding,torch.zeros(1,tokens.shape[1],dtype=torch.bool,device=padding.device)],1)),kwargs
  if variant!='baseline':handle=decoder.register_forward_pre_hook(inject,with_kwargs=True)
  started=time.monotonic()
  try:reply,updated=conversation.reply(case['question'],state,max_new_tokens=64)
  finally:
   if handle:handle.remove()
   memory.end_answer(snapshot)
  assert state==before
  assert torch.equal(tokens,frozen)
  row=dict(case=case['name'],kind=case['kind'],variant=variant,expected=case['expected'],answer=reply['answer'],exact=reply['answer']==case['expected'],
   seconds=round(time.monotonic()-started,3),memory_tokens=tokens.shape[1] if variant!='baseline' else 0,injected_steps=calls[0],
   frozen_during_answer=True,retention=retention)
  rows.append(row);(R/'answers.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(row,ensure_ascii=False),flush=True)

for n,v in decoder.state_dict().items():assert hashlib.sha256(v.detach().cpu().contiguous().numpy().tobytes()).hexdigest()==weights_before[n],n
guard.verify()
summary={}
for variant in protocol['variants']:
 current=[r for r in rows if r['variant']==variant];baseline=[r for r in rows if r['variant']=='baseline']
 summary[variant]=dict(exact=sum(r['exact'] for r in current),total=len(current),mean_seconds=round(sum(r['seconds'] for r in current)/len(current),3),
  changed_answers=sum(r['answer']!=b['answer'] for r,b in zip(current,baseline)),
  improved=sum(r['exact'] and not b['exact'] for r,b in zip(current,baseline)),
  worsened=sum(b['exact'] and not r['exact'] for r,b in zip(current,baseline)))
result=dict(summary=summary,weights_unchanged=True,frozen_rules_unchanged=True,production_changed=False,
 recurrent_snapshot_checks_passed=len(rows),automatic_topic_assignment_tested=False,model_sha256=record['sha256'])
(R/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
