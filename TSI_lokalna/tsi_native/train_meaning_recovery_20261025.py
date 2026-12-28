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
W=Path(__file__).resolve().parent;R=W/'meaning-recovery-20261025-v1';R.mkdir(exist_ok=True)
assert not (R/'protocol.json').exists(),'Keep prior runs'
torch.set_num_threads(2);torch.manual_seed(251201);rng=random.Random(251201)
P=W/'pairwise-meaning-20261025-v1';parent=json.loads((P/'result.json').read_text(encoding='utf-8'));path=P/parent['checkpoint'];parent['sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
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
prior=json.loads((W/'source-contrast-20261025-v1/data.json').read_text(encoding='utf-8'));original_new=prior['train'];previous=json.loads((W/'fact-binding-20261025-v1/data.json').read_text(encoding='utf-8'));protected=previous['protected']
clarify='Doprecyzuj znaczenie.';pairs=[];unclear=[]
for word in ('zamek','glip','frel','koda'):
 for variant in (0,1):
  question=f'Co oznacza {word}?' if variant==0 else f'Wyjaśnij słowo {word}.'
  prefix='' if variant==0 else 'Opis: '
  a=prefix+word.capitalize()+' to budowla.';b=prefix+word.capitalize()+' to mechanizm.'
  pairs.append((form([a],question,'Budowla.'),form([b],question,'Mechanizm.')))
  unclear.extend([form([],question,clarify),form([a,b],question,clarify)])
base_pairs=pairs[:]
reverse_unclear=[form([b['sources'][0],a['sources'][0]],a['question'],clarify) for a,b in base_pairs]
for word in ('zamek','glip','frel','koda'):
 q=f'Objaśnij znaczenie słowa {word}.'
 pairs.append((form([word.capitalize()+' to budowla.'],q,'Budowla.'),form([word.capitalize()+' to mechanizm.'],q,'Mechanizm.')))
train=[row for pair in pairs for row in pair]+unclear+reverse_unclear;monitor=train
# Fresh headwords and changed question/source forms: never used for fitting.
held=[]
for word in ('daz','vuk','rin'):
 for sense,answer in (('budowla','Budowla.'),('mechanizm','Mechanizm.')):
  held.extend([form([word.capitalize()+' to '+sense+'.'],f'Co oznacza {word}?',answer),form(['Opis: '+word.capitalize()+' to '+sense+'.'],f'Jakie znaczenie ma tutaj {word}?',answer)])
 held.extend([form([],f'Co oznacza {word}?',clarify),form([word.capitalize()+' to mechanizm.',word.capitalize()+' to budowla.'],f'Co oznacza {word}?',clarify)])
assert len(base_pairs)==8 and len(pairs)==12 and len(train)==48 and len(held)==18
protocol=dict(parent_sha256=parent['sha256'],device=str(device),train_n=len(train),positive_held_n=len(held),protected_n=len(protected),
 trainable='Both encoders, H512, decoder and learned F/U readout; compiled schema and truth projection frozen',
 objective='Target remaining old errors and reversed ambiguous meanings while preserving complete source-contrast pairs; fresh headwords held out',
 old_status_controls_used_as_rehearsal=True,positive_held_used_for_training_or_selection=False,max_seconds=420,max_steps=12,production_changed=False)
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




encparams=[p for p in source.parameters() if p.requires_grad];heads=[p for m in (decoder.status_hidden,decoder.status_output) for p in m.parameters() if p.requires_grad];head_ids={id(p) for p in heads};decparams=[p for p in decoder.parameters() if p.requires_grad and id(p) not in head_ids];params=encparams+decparams+heads
optimizer=torch.optim.AdamW([dict(params=encparams,lr=1e-7),dict(params=decparams,lr=1e-5),dict(params=heads,lr=2e-5)],weight_decay=0)
def nll(row):
 z,gold,_=logits(row);return F.cross_entropy(z,gold)
def pair_score():
 hits=exact([r for pair in base_pairs for r in pair]);return sum(hits[2*i] and hits[2*i+1] for i in range(len(base_pairs)))
def generate(rows,limit=24):
 output=[]
 for row in rows:
  extra={};word=row.get('word')
  if word is not None:extra['readout_word' if row.get('withheld') else 'memory_word']=word
  answer=runtime.answer(row['prompt'],decoder_text=row['decoder_prompt'],max_new_tokens=limit,**extra)['text']
  output.append(dict(question=row.get('question'),sources=row.get('sources'),expected=row['answer'],answer=answer,exact=answer==row['answer']))
 return output
old_hits=exact(protected);initial_old=sum(old_hits);failed=[i for i,v in enumerate(old_hits) if not v];initial_failed=failed[:];assert pair_score()==8 and all(exact(original_new))
safe=(copy.deepcopy(source.state_dict()),copy.deepcopy(decoder.state_dict()));best_old=initial_old;selected=0;steps=0;history=[];started=time.monotonic()
print(json.dumps(dict(phase='initial',old=initial_old,old_total=83,failed_indices=failed,complete_pairs=8)),flush=True)
for step in range(1,13):
 if time.monotonic()-started>420:break
 optimizer.zero_grad(set_to_none=True);total=0.;pair=pairs[(step-1)%len(pairs)]
 for row in pair:
  value=.1*nll(row);total+=float(value.detach());value.backward()
 value=.1*nll(reverse_unclear[(step-1)%len(reverse_unclear)]);total+=float(value.detach());value.backward()
 indices=list(dict.fromkeys([failed[(step-1)%len(failed)],failed[step%len(failed)]])) if failed else [(step-1)%56]
 if step%4==0:indices.append(56+(step-1)%27)
 for i in indices:
  value=(.7/len(indices))*nll(protected[i]);total+=float(value.detach());value.backward()
 torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True);optimizer.step();guard.verify();steps=step
 if step%4:continue
 old_hits=exact(protected);failed=[i for i,v in enumerate(old_hits) if not v];new_hits=exact(original_new);score=pair_score();ambiguity=sum(exact(reverse_unclear))
 record=dict(step=step,old=sum(old_hits),old_total=83,new=sum(new_hits),new_total=4,complete_pairs=score,pair_total=8,reversed_ambiguity=ambiguity,reversed_total=8,failed_indices=failed,seconds=round(time.monotonic()-started,1));history.append(record);print(json.dumps(record),flush=True)
 (R/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8')
 if all(new_hits) and score==8 and sum(old_hits)>best_old:
  safe=(copy.deepcopy(source.state_dict()),copy.deepcopy(decoder.state_dict()));best_old=sum(old_hits);selected=step
 if sum(old_hits)<60:break
 if all(old_hits) and all(new_hits) and score==8 and ambiguity==8:break
source.load_state_dict(safe[0]);decoder.load_state_dict(safe[1]);guard.verify()
for key,value in frozen_head.items():assert torch.equal(value,decoder.state_dict()[key].detach().cpu()),key
answers=generate(original_new);transfer=generate(held);retained=sum(exact(protected));score=pair_score();reversed_score=sum(exact(reverse_unclear))
restored_examples=generate([protected[i] for i in initial_failed],limit=128)
cp={**base,'encoder_checkpoint':{**base['encoder_checkpoint'],'weights':{k:v.detach().cpu().clone() for k,v in source.state_dict().items()}},'generator_weights':{k:v.detach().cpu().clone() for k,v in decoder.state_dict().items()},'parent_checkpoint_sha256':parent['sha256']}
target=R/'candidate.pt';torch.save(cp,target)
result=dict(parent_sha256=parent['sha256'],steps=steps,selected_step=selected,old_before=initial_old,old_after=retained,old_total=83,pairs_after=score,pair_total=8,new_after=sum(r['exact'] for r in answers),new_total=4,reversed_ambiguity=reversed_score,reversed_total=8,fresh_exact=sum(r['exact'] for r in transfer),fresh_total=len(held),answers=answers,fresh_answers=transfer,old_actual_examples=restored_examples,old_actual_correct=sum(r['exact'] for r in restored_examples),old_actual_total=len(restored_examples),checkpoint='candidate.pt',sha256=hashlib.sha256(target.read_bytes()).hexdigest(),frozen_logic_unchanged=guard.verify(),production_changed=False,qualifies_for_deployment=retained==83 and score==8 and reversed_score==8 and all(r['exact'] for r in answers) and all(r['exact'] for r in transfer) and all(r['exact'] for r in restored_examples))
(R/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False),flush=True)
