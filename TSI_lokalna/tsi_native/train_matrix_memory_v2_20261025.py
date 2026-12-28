"""Joint fact binding training with explicit rehearsal and immutable logic.

Held positive tasks never drive optimization or checkpoint selection. Previously
successful F/U controls now serve as declared rehearsal, not fresh evaluation.
This program never changes weights loaded by the deployed panel.
"""
from pathlib import Path
import copy,hashlib,json,random,time,torch
from torch.nn import functional as F
from ternary_readout_decoder import restore_readout
from matrix_memory_runtime import attach_matrix_memory
from ternary_memory_word import pack
from source_role_groups import source_role_groups
from conversation_frame_reader import ConversationFrameReader,GOALS
from unified_conversation import fresh_state
from adaptive_conversation_context import build_prompt
from logic_weight_guard import LogicWeightGuard
W=Path(__file__).resolve().parent;R=W/'matrix-memory-training-20261025-v2-retry1';R.mkdir(exist_ok=True)
assert not (R/'protocol.json').exists(),'Keep prior runs'
torch.set_num_threads(2);torch.manual_seed(251201);rng=random.Random(251201)
P=W/'meaning-recovery-20261025-v1';parent=json.loads((P/'result.json').read_text(encoding='utf-8'));path=P/parent['checkpoint'];parent['sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
base=torch.load(path,map_location='cpu',weights_only=True);runtime,_=restore_readout(base)
attach_matrix_memory(runtime,natural_entries=True)
device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
source=runtime.encoders.to(device).eval().requires_grad_(True);source.joint_gradients=True;source.coupling_enabled=False
decoder=runtime.decoder.to(device).eval().requires_grad_(True)
decoder.truth_projection.requires_grad_(False)
guard=LogicWeightGuard(source);frozen_head={n:v.detach().cpu().clone() for n,v in decoder.state_dict().items() if n.startswith('truth_projection.')}
tok=runtime.tokenizer;st=source._tokenizer;reader=ConversationFrameReader(W/'language-foundation-20261024-v1/history-memory-2/reader.pt')
bos,user,assistant,eos=[tok.token_to_id(t) for t in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
def form(sources,question,answer,word=None,withheld=False,task_goal=None,document_sources=False):
 state=fresh_state();state['relational']=[{'source':s} for s in sources];state['turns']=[] if document_sources else [dict(user=s,assistant='Przyjąłem informację.') for s in sources]
 if task_goal is not None and task_goal not in GOALS:raise ValueError('Unknown declared task goal')
 decision=reader.read(question) if task_goal is None else None
 goal=task_goal if task_goal is not None else decision['goal'] if decision.get('accepted') else 'other'
 prompt,_=build_prompt(state,question,goal,tok,role_tokens=getattr(runtime,'conversation_role_tokens',False));state['turns']=[];query,_=build_prompt(state,question,goal,tok)
 return dict(prompt=prompt,decoder_prompt=query,answer=answer,word=word,withheld=withheld,sources=sources,question=question)
from meaning_generalization_data_20261025 import datasets
meaning_form=lambda *args,**kwargs:form(*args,task_goal='other',document_sources=True,**kwargs)
dataset=datasets(meaning_form);train=dataset['train'];pairs=dataset['pairs'];unclear=dataset['unclear'];dev=dataset['dev'];held=dataset['held']
original_new=json.loads((W/'source-contrast-20261025-v1/data.json').read_text(encoding='utf-8'))['train']
previous=json.loads((W/'fact-binding-20261025-v1/data.json').read_text(encoding='utf-8'));protected=previous['protected']
prior_pairs=json.loads((W/'pairwise-meaning-20261025-v1/data.json').read_text(encoding='utf-8'))['train'][:16]
recent=original_new+prior_pairs
assert all(r['prompt'].splitlines()[0]=='Rozmowa TSI. Cel: other.' for r in train+dev+held)
assert all('Przyjąłem informację.' not in r['prompt'] for r in train+dev+held)
assert all(r['answer'] not in ('Budowla.','Mechanizm.') or r['relations'] for r in train)
(R/'dataset-split.json').write_text(json.dumps(dict(train_entities=['zamek','glip','vopa','rund'],dev_entities=['piv'],held_entities=['rovek','fim'],train_n=len(train),dev_n=len(dev),held_n=len(held),ground_truth='unique meaning of the requested entity; ignore unrelated entities; repeated identical values are consistent; absent or multiple values require clarification',definitions_scope='local exercise, not global facts'),ensure_ascii=False,indent=2),encoding='utf-8')
protocol=dict(parent_sha256=parent['sha256'],device=str(device),train_n=len(train),positive_held_n=len(held),protected_n=len(protected),
 trainable='Both encoders, H512, decoder, learned selectors and zero-initialized internal matrix projection; compiled schema and truth projection frozen',
 objective='Matrix-aware memory with explicit definition entry spans; old and recent skill replay; first eight-step adaptation check',
 old_status_controls_used_as_rehearsal=True,positive_held_used_for_training_or_selection=False,max_seconds=420,max_steps=8,production_changed=False)
(R/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8');(R/'data.json').write_text(json.dumps(dict(train=train,dev=dev,held=held,protected=protected),ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(dict(phase='prepared',**protocol)),flush=True)
cache={}
def tensors(row):
 key=(row['prompt'],row['decoder_prompt'],row['answer'])
 if key not in cache:
  encoded=st.encode(row['prompt']);ids=[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+encoded.ids+[st.token_to_id('[ASSISTANT]')]
  prefix=[bos,user]+tok.encode(row['decoder_prompt']).ids+[assistant];enc=tok.encode(row['answer']);gold=enc.ids+[eos]
  assert len(ids)<source.config['context'] and len(prefix)+len(gold)<=decoder.config['context']
  pad=torch.zeros(1,len(ids),dtype=torch.bool);pad[:,:2]=True;pad[:,-1]=True
  weights=torch.ones(len(gold))
  for word in row.get('emphasize',[]):
   start=row['answer'].index(word);end=start+len(word)
   for i,(a,z) in enumerate(enc.offsets):
    if z>start and a<end:weights[i]=3.
  cache[key]=(torch.tensor([ids]),torch.tensor([len(ids)]),torch.tensor([source_role_groups(row['prompt'],encoded)]),torch.cat([pad,pad],1),torch.tensor([prefix+gold[:-1]]),torch.tensor(gold),len(prefix)-1,weights)
 return [v.to(device).clone() if isinstance(v,torch.Tensor) else v for v in cache[key]]
def logits(row):
 x,p,groups,pad,ids,gold,start,weights=tensors(row);memory,padding=runtime.prepare_memory(x,p,groups);assert torch.equal(pad,padding)
 word=row.get('word')
 if word is not None and not row.get('withheld'):memory=decoder.condition_memory(memory,word,groups,pad)
 return decoder(ids,memory,pad,memory_word=word)[0,start:],gold,weights
@torch.inference_mode()
def exact(rows):
 hits=[]
 for row in rows:
  z,gold,_=logits(row);hits.append(bool(torch.equal(z.argmax(-1),gold)))
 return hits





bridge=list(decoder.matrix_memory_projection.parameters());bridge_ids={id(p) for p in bridge}
encparams=[p for p in source.parameters() if p.requires_grad];heads=[p for m in (decoder.status_hidden,decoder.status_output) for p in m.parameters() if p.requires_grad];head_ids={id(p) for p in heads};decparams=[p for p in decoder.parameters() if p.requires_grad and id(p) not in head_ids|bridge_ids];params=encparams+decparams+heads+bridge
optimizer=torch.optim.AdamW([dict(params=encparams,lr=1e-7),dict(params=decparams,lr=2e-5),dict(params=heads,lr=2e-5),dict(params=bridge,lr=2e-3)],weight_decay=0)
def nll(row,old=False):
 z,gold,_=logits(row);loss=F.cross_entropy(z,gold,reduction='none')
 if old:
  weights=torch.where(z.detach().argmax(-1)!=gold,4.,1.);return (loss*weights).sum()/weights.sum()
 return loss.mean()
def known():return all(exact(original_new)) and all(exact(prior_pairs))
def generate(rows,label,limit=32):
 output=[]
 for i,row in enumerate(rows):
  extra={};word=row.get('word')
  if word is not None:extra['readout_word' if row.get('withheld') else 'memory_word']=word
  answer=runtime.answer(row['prompt'],decoder_text=row['decoder_prompt'],max_new_tokens=limit,**extra)['text']
  output.append(dict(question=row.get('question'),sources=row.get('sources'),case_type=row.get('case_type'),expected=row['answer'],answer=answer,exact=answer==row['answer']))
  (R/(label+'.json')).write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf-8')
  if (i+1)%7==0:print(json.dumps(dict(phase=label,done=i+1,total=len(rows))),flush=True)
 return output
initial_old=sum(exact(protected));initial_dev=sum(exact(dev));assert known()
cached=W/'matrix-memory-training-20261025-v1'
assert json.loads((cached/'data.json').read_text(encoding='utf-8'))['held']==json.loads(json.dumps(held))
assert json.loads((cached/'protocol.json').read_text())['parent_sha256']==parent['sha256']
before=json.loads((cached/'held-before.json').read_text(encoding='utf-8'))
(R/'baseline-provenance.json').write_text(json.dumps(dict(source=str(cached.name),reason='Identical parent, prompts and zero-initialized projection; initial parity verified',held_before_reused=True),indent=2),encoding='utf-8')
print(json.dumps(dict(phase='baseline',old=initial_old,old_total=83,dev=initial_dev,dev_total=len(dev),held=sum(r['exact'] for r in before),held_total=len(held))),flush=True)
pair_order=list(range(len(pairs)));rng.shuffle(pair_order);unclear_order=list(range(len(unclear)));rng.shuffle(unclear_order)
safe=(copy.deepcopy(source.state_dict()),copy.deepcopy(decoder.state_dict()));best_dev=initial_dev;best_old=initial_old;selected=0;steps=0;failed=[i for i,v in enumerate(exact(protected)) if not v];history=[];started=time.monotonic()
choice_ids={answer:tok.encode(answer).ids[0] for answer in ('Budowla.','Mechanizm.','Doprecyzuj znaczenie.')}
assert len(set(choice_ids.values()))==3
def new_loss(row,opposite=None):
 z,gold,_=logits(row);ce=F.cross_entropy(z,gold)
 if opposite is not None:
  return .12*ce+.03*F.softplus(.5+z[0,choice_ids[opposite]]-z[0,gold[0]])
 competitors=torch.stack([z[0,choice_ids['Budowla.']],z[0,choice_ids['Mechanizm.']]])
 return .16*ce+.04*F.softplus(.5+competitors.max()-z[0,gold[0]])
for step in range(1,9):
 if time.monotonic()-started>420:break
 optimizer.zero_grad(set_to_none=True);a,b=pairs[pair_order[(step-1)%len(pair_order)]];total=0.
 for row,other in ((a,b),(b,a)):
  value=new_loss(row,other['answer']);total+=float(value.detach());value.backward()
 value=new_loss(unclear[unclear_order[(step-1)%len(unclear_order)]]);total+=float(value.detach());value.backward()
 value=.15*nll(recent[(step-1)%len(recent)]);total+=float(value.detach());value.backward()
 old_indices=[failed[(step-1)%len(failed)] if failed else (step-1)%56,56+(step-1)%27]
 for i in old_indices:
  value=.175*nll(protected[i],old=True);total+=float(value.detach());value.backward()
 torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True);optimizer.step();guard.verify();steps=step
 if step%4==0:print(json.dumps(dict(phase='learning',step=step,loss=total)),flush=True)
 if step%8:continue
 hits=exact(protected);failed=[i for i,v in enumerate(hits) if not v];development=sum(exact(dev));retained_known=known()
 row=dict(step=step,old=sum(hits),old_total=83,dev=development,dev_total=len(dev),known_meanings_retained=retained_known,failed_indices=failed,seconds=round(time.monotonic()-started,1));history.append(row);print(json.dumps(row),flush=True)
 (R/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8')
 if retained_known and sum(hits)>=initial_old and (development>best_dev or development==best_dev and sum(hits)>best_old):
  safe=(copy.deepcopy(source.state_dict()),copy.deepcopy(decoder.state_dict()));best_dev=development;best_old=sum(hits);selected=step
 if sum(hits)<75:break
source.load_state_dict(safe[0]);decoder.load_state_dict(safe[1]);guard.verify()
for key,value in frozen_head.items():assert torch.equal(value,decoder.state_dict()[key].detach().cpu()),key
after=generate(held,'held-after');old_hits=exact(protected);retained_known=known()
cp={**base,'format':'tsi_matrix_memory_readout_v1','natural_definition_entries':True,'encoder_checkpoint':{**base['encoder_checkpoint'],'weights':{k:v.detach().cpu().clone() for k,v in source.state_dict().items()}},'generator_weights':{k:v.detach().cpu().clone() for k,v in decoder.state_dict().items()},'parent_checkpoint_sha256':parent['sha256']}
target=R/'candidate.pt';torch.save(cp,target)
def paired_correct(answers):
 # Each held entity has five adjacent opposite-meaning pairs, then four U cases.
 return sum(answers[offset+2*i]['exact'] and answers[offset+2*i+1]['exact'] for offset in range(0,len(answers),14) for i in range(5))
result=dict(parent_sha256=parent['sha256'],steps=steps,selected_step=selected,train_n=len(train),dev_before=initial_dev,dev_after=sum(exact(dev)),dev_total=len(dev),old_before=initial_old,old_after=sum(old_hits),old_total=83,held_before=sum(r['exact'] for r in before),held_after=sum(r['exact'] for r in after),held_total=len(held),held_complete_pairs_before=paired_correct(before),held_complete_pairs_after=paired_correct(after),held_pair_total=10,known_meanings_retained=retained_known,answers=after,checkpoint='candidate.pt',sha256=hashlib.sha256(target.read_bytes()).hexdigest(),frozen_logic_unchanged=guard.verify(),declared_task_preserved=True,fabricated_source_turns=False,recent_skill_replay_n=len(recent),production_changed=False,qualifies_for_deployment=all(old_hits) and retained_known and all(r['exact'] for r in after))
(R/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in result.items() if k!='answers'},ensure_ascii=False),flush=True)
