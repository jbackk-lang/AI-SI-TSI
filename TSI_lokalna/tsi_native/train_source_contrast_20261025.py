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
W=Path(__file__).resolve().parent;R=W/'source-contrast-20261025-v1';R.mkdir(exist_ok=True)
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
from meaning_network import MeaningNetwork
network=MeaningNetwork(Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general'))))
branches=network.lookup('zamek')
building=next(r for r in branches if any('budynek warowny' in g for g in r['glosses']))
mechanism=next(r for r in branches if any('mechanizm zamykający' in g for g in r['glosses']))
meaning_a='Zamek to budowla.';meaning_b='Zamek to mechanizm.';question='Co oznacza zamek?';clarify='Doprecyzuj znaczenie.'
train=[form([meaning_a],question,'Budowla.'),form([meaning_b],question,'Mechanizm.'),form([],question,clarify),form([meaning_a,meaning_b],question,clarify)]
for row,kind in zip(train,['selected_building','selected_mechanism','missing_source','ambiguous_source']):row['kind']=kind
held=[form(['W tym opisie zamek to budowla.'],question,'Budowla.'),form(['W tym opisie zamek to mechanizm.'],question,'Mechanizm.'),form(['Glip to budowla.'],'Co oznacza glip?','Budowla.'),form(['Glip to mechanizm.'],'Co oznacza glip?','Mechanizm.'),form([meaning_a],'Czym jest zamek w podanym znaczeniu?','Budowla.'),form([meaning_b],'Czym jest zamek w podanym znaczeniu?','Mechanizm.'),form([],'Czym jest zamek w podanym znaczeniu?',clarify),form([meaning_b,meaning_a],question,clarify)]
previous=json.loads((W/'fact-binding-20261025-v1/data.json').read_text(encoding='utf-8'));protected=previous['protected'];monitor=train
(R/'meaning-provenance.json').write_text(json.dumps([dict(word=r['word'],sense_id=r['id'],glosses=r['glosses'],source=r['source']) for r in (building,mechanism)],ensure_ascii=False,indent=2),encoding='utf-8')
protocol=dict(parent_sha256=parent['sha256'],device=str(device),train_n=len(train),positive_held_n=len(held),protected_n=0,
 trainable='Both encoders including H512 and decoder; schema matrices and existing F/U readout frozen',
 objective='Same question, different source: two senses, missing source and ambiguity; balanced joint fitting and independent paraphrase/novel-word evaluation',
 old_status_controls_used_as_rehearsal=False,positive_held_used_for_training_or_selection=False,max_seconds=420,max_steps=32,production_changed=False)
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
optimizer=torch.optim.AdamW([dict(params=[p for p in source.parameters() if p.requires_grad],lr=1e-6),dict(params=[p for p in decoder.parameters() if p.requires_grad],lr=1e-4)],weight_decay=0)
def generate(rows):
 output=[]
 for row in rows:
  result=runtime.answer(row['prompt'],decoder_text=row['decoder_prompt'],max_new_tokens=24)
  output.append(dict(question=row['question'],expected=row['answer'],answer=result['text'],exact=result['text']==row['answer']))
 return output
before=generate(train);history=[];started=time.monotonic();steps=0
for step in range(1,33):
 if time.monotonic()-started>420:break
 optimizer.zero_grad(set_to_none=True);total=0.
 for row in train:
  z,gold,weights=logits(row);value=F.cross_entropy(z,gold)/len(train);total+=float(value.detach());value.backward()
 torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True);optimizer.step();guard.verify();steps=step
 if step%4:continue
 hits=exact(train);record=dict(step=step,loss=total,train_exact=sum(hits),total=4,seconds=round(time.monotonic()-started,1));history.append(record)
 (R/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8');print(json.dumps(record),flush=True)
 if all(hits):break
after=generate(train);transfer=generate(held);retained=sum(exact(protected))
cp={**base,'encoder_checkpoint':{**base['encoder_checkpoint'],'weights':{k:v.detach().cpu().clone() for k,v in source.state_dict().items()}},'generator_weights':{k:v.detach().cpu().clone() for k,v in decoder.state_dict().items()},'parent_checkpoint_sha256':parent['sha256']}
torch.save(cp,R/'candidate.pt')
result=dict(parent_sha256=parent['sha256'],architecture_changed=False,old_answers_protected=False,production_changed=False,steps=steps,parameters=sum(p.numel() for p in source.parameters())+sum(p.numel() for p in decoder.parameters()),decoder_config=decoder.config,before_exact=sum(r['exact'] for r in before),after_exact=sum(r['exact'] for r in after),train_total=4,transfer_exact=sum(r['exact'] for r in transfer),transfer_total=len(held),protected_exact=retained,protected_total=len(protected),checkpoint='candidate.pt',before=before,after=after,transfer=transfer,frozen_logic_unchanged=guard.verify(),diagnostic_only=True)
(R/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False),flush=True)
