"""Joint fact binding training with explicit rehearsal and immutable logic.

Held positive tasks never drive optimization or checkpoint selection. Previously
successful F/U controls now serve as declared rehearsal, not fresh evaluation.
This program never changes weights loaded by the deployed panel.
"""
from pathlib import Path
import copy,hashlib,json,random,time,torch
from torch.nn import functional as F
from ternary_readout_decoder import restore_readout
from matrix_memory_runtime import attach_matrix_memory,matrix_memory_features
from ternary_memory_word import pack
from source_role_groups import source_role_groups
from conversation_frame_reader import ConversationFrameReader,GOALS
from unified_conversation import fresh_state
from adaptive_conversation_context import build_prompt
from logic_weight_guard import LogicWeightGuard
W=Path(__file__).resolve().parent;R=W/'matrix-memory-warmup-20261025-v1';R.mkdir(exist_ok=True)
assert not (R/'protocol.json').exists(),'Keep prior runs'
torch.set_num_threads(2);torch.manual_seed(251201);rng=random.Random(251201)
P=W/'meaning-recovery-20261025-v1';parent=json.loads((P/'result.json').read_text(encoding='utf-8'));path=P/parent['checkpoint'];parent['sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
base=torch.load(path,map_location='cpu',weights_only=True);runtime,_=restore_readout(base)
attach_matrix_memory(runtime,natural_entries=True)
device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
source=runtime.encoders.to(device).eval().requires_grad_(False);source.joint_gradients=True;source.coupling_enabled=False
decoder=runtime.decoder.to(device).eval().requires_grad_(False)
decoder.matrix_memory_projection.requires_grad_(True)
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
 trainable='Only 1344 matrix-memory projection parameters; both encoders and the complete original decoder frozen',
 objective='Warm up matrix projection with frozen original weights; preserve individual baseline-correct responses and replay parent distributions',
 old_status_controls_used_as_rehearsal=True,positive_held_used_for_training_or_selection=False,max_seconds=480,max_steps=96,production_changed=False)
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
frozen_cache={}
def frozen_inputs(row):
 x,p,groups,pad,ids,gold,start,weights=tensors(row)
 key=row['prompt']
 if key not in frozen_cache:
  with torch.inference_mode(False),torch.no_grad():
   first=source.cores[0].represent(x,p,groups)[1]
   second=source.cores[1].represent(x,p,groups)[1]
   features,present=matrix_memory_features(source,x,p,groups,second)
   frozen_cache[key]=(torch.cat((first,second),1).detach(),features.detach(),present.detach())
 return x,p,groups,pad,ids,gold,start,weights,frozen_cache[key]
def logits(row,parent_only=False):
 x,p,groups,pad,ids,gold,start,weights,(memory,features,present)=frozen_inputs(row)
 if not parent_only:
  residual=decoder.matrix_memory_projection(features)*present
  memory=memory+torch.cat((residual,residual),1)
 word=row.get('word')
 if word is not None and not row.get('withheld'):memory=decoder.condition_memory(memory,word,groups,pad)
 return decoder(ids,memory,pad,memory_word=word)[0,start:],gold,weights
@torch.inference_mode()
def exact(rows):
 hits=[]
 for row in rows:
  z,gold,_=logits(row);hits.append(bool(torch.equal(z.argmax(-1),gold)))
 return hits





# Appended to the explicit setup by prepare_matrix_warmup_20261025.py.
projection=decoder.matrix_memory_projection
params=list(projection.parameters())
assert sum(p.numel() for p in params)==1344
assert [n for n,p in decoder.named_parameters() if p.requires_grad]==['matrix_memory_projection.weight']
assert not any(p.requires_grad for p in source.parameters())
optimizer=torch.optim.AdamW(params,lr=2e-3,weight_decay=0)
parent_probabilities={}

def distillation(row):
 key=json.dumps(row,sort_keys=True,ensure_ascii=False)
 if key not in parent_probabilities:
  with torch.no_grad():parent_probabilities[key]=logits(row,parent_only=True)[0].softmax(-1).detach()
 z,_,_=logits(row)
 return F.kl_div(z.log_softmax(-1),parent_probabilities[key],reduction='batchmean')

def new_loss(row):
 z,gold,_=logits(row)
 return F.cross_entropy(z,gold)

def known():return all(exact(original_new)) and all(exact(prior_pairs))

def generate(rows,label):
 output=[]
 for i,row in enumerate(rows):
  extra={};word=row.get('word')
  if word is not None:extra['readout_word' if row.get('withheld') else 'memory_word']=word
  answer=runtime.answer(row['prompt'],decoder_text=row['decoder_prompt'],max_new_tokens=32,**extra)['text']
  output.append(dict(question=row.get('question'),sources=row.get('sources'),case_type=row.get('case_type'),expected=row['answer'],answer=answer,exact=answer==row['answer']))
  (R/(label+'.json')).write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf-8')
  if (i+1)%7==0:print(json.dumps(dict(phase=label,done=i+1,total=len(rows))),flush=True)
 return output

# Check cached training memory against the actual inference implementation.
for row in [train[0],train[3],protected[71]]:
 with torch.no_grad():
  x,p,g,pad,ids,gold,start,_=tensors(row)
  memory,padding=runtime.prepare_memory(x,p,g)
  assert torch.equal(pad,padding)
  word=row.get('word')
  if word is not None and not row.get('withheld'):memory=decoder.condition_memory(memory,word,g,pad)
  z=decoder(ids,memory,pad,memory_word=word)[0,start:]
  torch.testing.assert_close(z,logits(row)[0],rtol=0,atol=0)
initial_hits=exact(protected);initial_old=sum(initial_hits);initial_dev=sum(exact(dev));assert known()
print(json.dumps(dict(phase='baseline',old=initial_old,old_total=len(protected),dev=initial_dev,dev_total=len(dev),cached_path_exact=True,trainable_parameters=1344)),flush=True)
pair_order=list(range(len(pairs)));rng.shuffle(pair_order)
safe=copy.deepcopy(projection.state_dict());best_dev=initial_dev;selected=0;steps=0;history=[];started=time.monotonic()
for step in range(1,97):
 if time.monotonic()-started>480:break
 optimizer.zero_grad(set_to_none=True);a,b=pairs[pair_order[(step-1)%len(pairs)]];total=0.
 for row,weight in ((a,.15),(b,.15),(unclear[(step-1)%len(unclear)],.20)):
  loss=weight*new_loss(row);total+=float(loss.detach());loss.backward()
 for row,weight in ((recent[(step-1)%len(recent)],.15),(protected[(step-1)%len(protected)],.35)):
  loss=weight*distillation(row);total+=float(loss.detach());loss.backward()
 torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True);optimizer.step();steps=step
 if step%8==0:print(json.dumps(dict(phase='warmup',step=step,loss=total,projection_norm=float(projection.weight.detach().norm()))),flush=True)
 if step%16:continue
 hits=exact(protected);development=sum(exact(dev));retained=known()
 preserved=all(not old or new for old,new in zip(initial_hits,hits))
 record=dict(step=step,old=sum(hits),old_total=len(protected),baseline_correct_preserved=preserved,dev=development,dev_total=len(dev),known_meanings_retained=retained,seconds=round(time.monotonic()-started,1))
 history.append(record);(R/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8');print(json.dumps(record),flush=True)
 if preserved and retained and development>best_dev:
  safe=copy.deepcopy(projection.state_dict());best_dev=development;selected=step
 if sum(hits)<75:break
projection.load_state_dict(safe);guard.verify()
for name,value in source.state_dict().items():assert torch.equal(value.cpu(),base['encoder_checkpoint']['weights'][name]),name
for name,value in base['generator_weights'].items():assert torch.equal(value,decoder.state_dict()[name].cpu()),name
after=generate(held,'held-after');hits=exact(protected);retained=known()
cp={**base,'format':'tsi_matrix_memory_readout_v1','natural_definition_entries':True,'generator_weights':{k:v.detach().cpu().clone() for k,v in decoder.state_dict().items()},'parent_checkpoint_sha256':parent['sha256'],'training_stage':'matrix_projection_warmup'}
target=R/'candidate.pt';torch.save(cp,target)
cached=W/'matrix-memory-training-20261025-v1'
assert json.loads((cached/'data.json').read_text(encoding='utf-8'))['held']==json.loads(json.dumps(held))
before=json.loads((cached/'held-before.json').read_text(encoding='utf-8'))
result=dict(parent_sha256=parent['sha256'],steps=steps,selected_step=selected,old_before=initial_old,old_after=sum(hits),old_total=len(protected),baseline_correct_preserved=all(not old or new for old,new in zip(initial_hits,hits)),dev_before=initial_dev,dev_after=sum(exact(dev)),dev_total=len(dev),held_before=sum(r['exact'] for r in before),held_after=sum(r['exact'] for r in after),held_total=len(held),held_complete_pairs_after=sum(after[offset+2*i]['exact'] and after[offset+2*i+1]['exact'] for offset in (0,14) for i in range(5)),known_meanings_retained=retained,original_encoder_and_decoder_weights_unchanged=True,frozen_logic_unchanged=guard.verify(),trainable_parameters=1344,checkpoint='candidate.pt',sha256=hashlib.sha256(target.read_bytes()).hexdigest(),production_changed=False,qualifies_for_deployment=all(hits) and retained and all(r['exact'] for r in after),answers=after)
(R/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in result.items() if k!='answers'}),flush=True)
