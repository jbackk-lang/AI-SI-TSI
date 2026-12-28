"""Joint fact binding training with explicit rehearsal and immutable logic.

Held positive tasks never drive optimization or checkpoint selection. Previously
successful F/U controls now serve as declared rehearsal, not fresh evaluation.
This program never changes weights loaded by the deployed panel.
"""
from pathlib import Path
import copy,hashlib,json,random,time,torch
from torch.nn import functional as F
from ternary_readout_decoder import restore_readout
from ternary_memory_word import pack
from source_role_groups import source_role_groups
from conversation_frame_reader import ConversationFrameReader
from unified_conversation import fresh_state
from adaptive_conversation_context import build_prompt
from logic_weight_guard import LogicWeightGuard
W=Path(__file__).resolve().parent;R=W/'information-wave-232332-20261025-v1';R.mkdir(exist_ok=True)
assert not (R/'protocol.json').exists(),'Keep prior runs'
torch.set_num_threads(2);torch.manual_seed(251201);rng=random.Random(251201)
P=W/'source-readout-rehearsal-20261025';parent=json.loads((P/'result.json').read_text());path=P/parent['checkpoint'];assert hashlib.sha256(path.read_bytes()).hexdigest()==parent['sha256']
base=torch.load(path,map_location='cpu',weights_only=True);runtime,_=restore_readout(base)
device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
source=runtime.encoders.to(device).eval().requires_grad_(True);source.joint_gradients=True;source.coupling_enabled=False
decoder=runtime.decoder.to(device).eval().requires_grad_(True)
for head in (decoder.status_hidden,decoder.status_output,decoder.truth_projection):head.requires_grad_(False)
guard=LogicWeightGuard(source);frozen_head={n:v.detach().cpu().clone() for n,v in decoder.state_dict().items() if n.startswith(('status_hidden.','status_output.','truth_projection.'))}
tok=runtime.tokenizer;st=source._tokenizer;reader=ConversationFrameReader(W/'language-foundation-20261024-v1/history-memory-2/reader.pt')
bos,user,assistant,eos=[tok.token_to_id(t) for t in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
def form(sources,question,answer,word=None,withheld=False):
 state=fresh_state();state['relational']=[{'source':s} for s in sources];state['turns']=[dict(user=s,assistant='Przyjąłem informację.') for s in sources]
 decision=reader.read(question);goal=decision['goal'] if decision.get('accepted') else 'other'
 prompt,_=build_prompt(state,question,goal,tok,role_tokens=getattr(runtime,'conversation_role_tokens',False));state['turns']=[];query,_=build_prompt(state,question,goal,tok)
 return dict(prompt=prompt,decoder_prompt=query,answer=answer,word=word,withheld=withheld,sources=sources,question=question)
train=[];held=[]
# Explicitly supplied short category statements: learn to read a source before
# reproducing long dictionary glosses. A separate subject split tests transfer.
categories=[('Trójkąt','figura','Figura.'),('Kwadrat','figura','Figura.'),('Rower','pojazd','Pojazd.'),('Samochód','pojazd','Pojazd.'),('Pies','zwierzę','Zwierzę.'),('Kot','zwierzę','Zwierzę.'),('Godzina','jednostka czasu','Jednostka czasu.'),('Minuta','jednostka czasu','Jednostka czasu.')]
for term,category,answer in categories:
 for question in (f'Co oznacza {term.lower()}?',f'Czym jest {term.lower()}?'):
  row=form([f'{term} to {category}.'],question,answer);row['kind']='short_source_category';train.append(row)
for term,category,answer in categories:
 foil=next(r for r in categories if r[1]!=category)
 row=form([f'{foil[0]} to {foil[1]}.',f'{term} to {category}.'],f'Czym jest {term.lower()}?',answer);row['kind']='distractor_binding';train.append(row)
for term in ('glipdar','glipfen','gliplom','glipnor'):
 row=form([],f'Co oznacza {term}?','Nie wiem.');row['kind']='unknown_word';train.append(row)
for term,category,answer in [('Prostokąt','figura','Figura.'),('Autobus','pojazd','Pojazd.'),('Królik','zwierzę','Zwierzę.'),('Sekunda','jednostka czasu','Jednostka czasu.')]:
 for question in (f'Co oznacza {term.lower()}?',f'Czym jest {term.lower()}?'):held.append(form([f'{term} to {category}.'],question,answer))
for term in ('glipzar','glipbel','glipcel','glipdel'):held.append(form([],f'Co oznacza {term}?','Nie wiem.'))
previous=json.loads((W/'fact-binding-20261025-v1/data.json').read_text(encoding='utf-8'))
protected=previous['protected'];status=protected[56:];assert len(protected)==83
monitor=[train[i] for i in (0,2,4,6,8,10,12,14,16,20,24,27)]
all_rows=train;held=[all_rows[i] for i in (2,6,10,14)];train=[all_rows[i] for i in (0,1,4,5,8,9,12,13)];monitor=train
protocol=dict(parent_sha256=parent['sha256'],device=str(device),train_n=len(train),positive_held_n=len(held),protected_n=0,
 trainable='Both encoders including H512 and decoder; schema matrices and existing F/U readout frozen',
 objective='Compare 2-3-2-3-3-2 information blocks with a shuffled identical multiset; diagnostic only, no automatic deployment',
 old_status_controls_used_as_rehearsal=False,positive_held_used_for_training_or_selection=False,max_seconds=240,max_steps=30,production_changed=False)
(R/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8');(R/'data.json').write_text(json.dumps(dict(train=train,held=held,protected=protected),ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(dict(phase='prepared',**protocol)),flush=True)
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
 x,p,groups,pad,ids,gold,start,weights=tensors(row);memory=torch.cat([c.represent(x,p,groups)[1] for c in source.cores],1)
 word=row.get('word')
 if word is not None and not row.get('withheld'):memory=decoder.condition_memory(memory,word,groups,pad)
 return decoder(ids,memory,pad,memory_word=word)[0,start:],gold,weights
@torch.inference_mode()
def exact(rows):
 hits=[]
 for row in rows:
  z,gold,_=logits(row);hits.append(bool(torch.equal(z.argmax(-1),gold)))
 return hits


params=[p for p in source.parameters() if p.requires_grad]+[p for p in decoder.parameters() if p.requires_grad]
origin=(copy.deepcopy(source.state_dict()),copy.deepcopy(decoder.state_dict()))
wave=[]
for cycle in range(2):
 for block,repeats in enumerate((2,3,2,3,3,2)):
  concept=(cycle*6+block)%4
  wave.extend(concept*2+(j%2) for j in range(repeats))
shuffled=wave[:];random.Random(2523233).shuffle(shuffled)
assert sorted(wave)==sorted(shuffled) and len(wave)==30
def generate(rows):
 output=[]
 for row in rows:
  answer=runtime.answer(row['prompt'],decoder_text=row['decoder_prompt'],max_new_tokens=12)['text']
  output.append(dict(question=row['question'],expected=row['answer'],answer=answer,exact=answer==row['answer']))
 return output
results={}
for label,order in [('wave_232332',wave),('same_information_shuffled',shuffled)]:
 source.load_state_dict(origin[0]);decoder.load_state_dict(origin[1]);torch.manual_seed(2523233)
 optimizer=torch.optim.AdamW([dict(params=[p for p in source.parameters() if p.requires_grad],lr=1e-6),dict(params=[p for p in decoder.parameters() if p.requires_grad],lr=1e-4)],weight_decay=0)
 started=time.monotonic();history=[];completed=[]
 for step,index in enumerate(order,1):
  if time.monotonic()-started>240:break
  optimizer.zero_grad(set_to_none=True);z,gold,_=logits(train[index]);loss=F.cross_entropy(z,gold);loss.backward()
  torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True);optimizer.step();guard.verify();completed.append(index)
  if step%4==0 or step==len(order):
   row=dict(arm=label,step=step,loss=float(loss.detach()),train_exact=sum(exact(train)),train_total=len(train),seconds=round(time.monotonic()-started,1));history.append(row);print(json.dumps(row),flush=True)
   (R/(label+'-history.json')).write_text(json.dumps(history,indent=2),encoding='utf-8')
 trained=generate(train);transfer=generate(held);retained=sum(exact(protected))
 cp={**base,'encoder_checkpoint':{**base['encoder_checkpoint'],'weights':{k:v.detach().cpu().clone() for k,v in source.state_dict().items()}},'generator_weights':{k:v.detach().cpu().clone() for k,v in decoder.state_dict().items()},'parent_checkpoint_sha256':parent['sha256']}
 target=R/(label+'.pt');torch.save(cp,target)
 results[label]=dict(steps=len(completed),order=completed,train_exact=sum(r['exact'] for r in trained),train_total=len(train),held_exact=sum(r['exact'] for r in transfer),held_total=len(held),protected_exact=retained,protected_total=len(protected),answers=trained,held_answers=transfer,checkpoint=target.name,sha256=hashlib.sha256(target.read_bytes()).hexdigest(),seconds=round(time.monotonic()-started,1))
 (R/'partial-results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
del origin
result=dict(parent_sha256=parent['sha256'],equal_information_and_steps=results['wave_232332']['steps']==results['same_information_shuffled']['steps']==30,pattern=[2,3,2,3,3,2],arms=results,architecture_changed=False,production_changed=False,old_answers_protected=False,physical_resonance_established=False,diagnostic_only=True)
(R/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False),flush=True)
