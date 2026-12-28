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
W=Path(__file__).resolve().parent;R=W/'source-consolidation-20261025-v1';R.mkdir(exist_ok=True)
assert not (R/'protocol.json').exists(),'Keep prior runs'
torch.set_num_threads(2);torch.manual_seed(251201);rng=random.Random(251201)
P=W/'source-contrast-20261025-v1';parent=json.loads((P/'result.json').read_text(encoding='utf-8'));path=P/parent['checkpoint'];parent['sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
base=torch.load(path,map_location='cpu',weights_only=True);runtime,_=restore_readout(base)
device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
source=runtime.encoders.to(device).eval().requires_grad_(True);source.joint_gradients=True;source.coupling_enabled=False
decoder=runtime.decoder.to(device).eval().requires_grad_(True)
decoder.truth_projection.requires_grad_(False)
guard=LogicWeightGuard(source);frozen_head={n:v.detach().cpu().clone() for n,v in decoder.state_dict().items() if n.startswith('truth_projection.')}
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
original_new=train[:];prior_held=held[:]
for prefix in ('Opis: ','Znaczenie w tym zdaniu: '):
 for sentence,answer in ((meaning_a,'Budowla.'),(meaning_b,'Mechanizm.')):
  for q in ('Podaj znaczenie słowa zamek.','Co oznacza tutaj zamek?'):train.append(form([prefix+sentence],q,answer))
held=[]
for sense,answer in (('budowla','Budowla.'),('mechanizm','Mechanizm.')):
 held.extend([form([f'W tej rozmowie słowo zamek oznacza {sense}.'],question,answer),form([f'Zamek oznacza tu {sense}.'],'Wyjaśnij słowo zamek.',answer),form([f'Flep to {sense}.'],'Co oznacza flep?',answer)])
held.extend([form([],'Podaj znaczenie słowa flep.',clarify),form(['Flep to budowla.','Flep to mechanizm.'],'Co oznacza flep?',clarify)])
for sentence,answer in ((meaning_a,'Budowla.'),(meaning_b,'Mechanizm.')):
 for reverse in (False,True):
  sources=[sentence,'Rower to pojazd.'];held.append(form(list(reversed(sources)) if reverse else sources,question,answer))
assert len(train)==12 and len(held)==12
protocol=dict(parent_sha256=parent['sha256'],device=str(device),train_n=len(train),positive_held_n=len(held),protected_n=len(protected),
 trainable='Both encoders, H512, decoder and learned F/U readout; compiled schema and truth projection frozen',
 objective='Preserve four source contrasts while restoring old answers; jointly recalibrate learned readout, augment paraphrases, evaluate fresh sources',
 old_status_controls_used_as_rehearsal=True,positive_held_used_for_training_or_selection=False,max_seconds=480,max_steps=16,production_changed=False)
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


encparams=[p for p in source.parameters() if p.requires_grad]
heads=[p for module in (decoder.status_hidden,decoder.status_output) for p in module.parameters() if p.requires_grad]
head_ids={id(p) for p in heads};decparams=[p for p in decoder.parameters() if p.requires_grad and id(p) not in head_ids];params=encparams+decparams+heads
optimizer=torch.optim.AdamW([dict(params=encparams,lr=1e-7),dict(params=decparams,lr=1e-5),dict(params=heads,lr=2e-5)],weight_decay=0)
def generate(rows):
 output=[]
 for row in rows:
  extra={};word=row.get('word')
  if word is not None:extra['readout_word' if row.get('withheld') else 'memory_word']=word
  result=runtime.answer(row['prompt'],decoder_text=row['decoder_prompt'],max_new_tokens=32,**extra)
  output.append(dict(question=row.get('question'),expected=row['answer'],answer=result['text'],exact=result['text']==row['answer']))
 return output
def loss(row):
 z,gold,_=logits(row);return F.cross_entropy(z,gold)
old_hits=exact(protected);initial_old=sum(old_hits);initial_new=sum(exact(original_new));assert initial_new==4
failed=[i for i,v in enumerate(old_hits) if not v]
safe=(copy.deepcopy(source.state_dict()),copy.deepcopy(decoder.state_dict()));best_old=initial_old;selected=0;history=[];started=time.monotonic();steps=0
print(json.dumps(dict(phase='initial',old=initial_old,old_total=83,new=initial_new,new_total=4)),flush=True)
for step in range(1,17):
 if time.monotonic()-started>480:break
 optimizer.zero_grad(set_to_none=True);total=0.
 new_rows=[original_new[(step-1)%4],train[4+(step-1)%8]]
 old_indices=[failed[(step-1)%len(failed)] if failed else (step-1)%48,56+(step-1)%27,48+(step-1)%8 if step%2==0 else (step-1)%48]
 for row in new_rows:
  value=loss(row)/4;total+=float(value.detach());value.backward()
 for i in old_indices:
  value=loss(protected[i])/6;total+=float(value.detach());value.backward()
 torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True);optimizer.step();guard.verify();steps=step
 if step%4:continue
 old_hits=exact(protected);failed=[i for i,v in enumerate(old_hits) if not v];new_hits=exact(original_new)
 record=dict(step=step,loss=total,old=sum(old_hits),old_total=83,new=sum(new_hits),new_total=4,failed_indices=failed,seconds=round(time.monotonic()-started,1));history.append(record);print(json.dumps(record),flush=True)
 (R/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8')
 if all(new_hits) and sum(old_hits)>best_old:
  safe=(copy.deepcopy(source.state_dict()),copy.deepcopy(decoder.state_dict()));best_old=sum(old_hits);selected=step
 if sum(old_hits)<42:break
 if all(old_hits) and all(new_hits):break
source.load_state_dict(safe[0]);decoder.load_state_dict(safe[1]);guard.verify()
for key,value in frozen_head.items():assert torch.equal(value,decoder.state_dict()[key].detach().cpu()),key
answers=generate(original_new);transfer=generate(held);retained=sum(exact(protected))
cp={**base,'encoder_checkpoint':{**base['encoder_checkpoint'],'weights':{k:v.detach().cpu().clone() for k,v in source.state_dict().items()}},'generator_weights':{k:v.detach().cpu().clone() for k,v in decoder.state_dict().items()},'parent_checkpoint_sha256':parent['sha256']}
target=R/'candidate.pt';torch.save(cp,target)
result=dict(parent_sha256=parent['sha256'],steps=steps,selected_step=selected,new_before=initial_new,new_after=sum(r['exact'] for r in answers),new_total=4,old_before=initial_old,old_after=retained,old_total=83,fresh_exact=sum(r['exact'] for r in transfer),fresh_total=len(held),answers=answers,fresh_answers=transfer,checkpoint='candidate.pt',sha256=hashlib.sha256(target.read_bytes()).hexdigest(),frozen_logic_unchanged=guard.verify(),learned_readout_trainable=True,production_changed=False,qualifies_for_deployment=retained==83 and all(r['exact'] for r in answers) and all(r['exact'] for r in transfer))
(R/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False),flush=True)
