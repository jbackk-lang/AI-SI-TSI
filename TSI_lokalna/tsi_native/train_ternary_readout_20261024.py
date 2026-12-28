"""Train a native conditional readout after the known-example rehearsal.

Backbone is fixed for this alignment stage. No-text-lookup runtime; the learned
head predicts vocabulary logits from decoder hidden states and role features.
Confirmed inputs and ordinary conversation keep the parent path exactly.
"""
from pathlib import Path
import copy,hashlib,json,random,time,torch
from torch.nn import functional as F
from ternary_memory_decoder import restore_ternary
from ternary_readout_decoder import TernaryReadoutDecoder
from source_role_groups import source_role_groups
from logic_weight_guard import LogicWeightGuard
from conversation_frame_reader import ConversationFrameReader
from unified_conversation import fresh_state
from packed_memory_conversation import PackedMemoryConversation
from packed_conversation_memory import encode
W=Path(__file__).resolve().parent;P=W/'ternary-memory-rehearsal-20261024';R=W/'ternary-readout-20261024';R.mkdir(exist_ok=True)
assert not (R/'protocol.json').exists(),'Preserve previous run'
torch.set_num_threads(2);torch.manual_seed(241221);rng=random.Random(241221)
record=json.loads((P/'result.json').read_text());assert record['protected_exact']==59
base=torch.load(P/record['checkpoint'],weights_only=True,map_location='cpu');runtime,guard=restore_ternary(base)
source=runtime.encoders.eval().requires_grad_(False);old=runtime.decoder.eval().requires_grad_(False)
decoder=TernaryReadoutDecoder(context_width=old.context_width,status_width=128,**old.config).eval()
missing=decoder.load_state_dict(old.state_dict(),strict=False);assert set(missing.missing_keys)=={'status_hidden.weight','status_hidden.bias','status_output.weight','status_output.bias'} and not missing.unexpected_keys
decoder.requires_grad_(False);decoder.status_hidden.requires_grad_(True);decoder.status_output.requires_grad_(True);runtime.decoder=decoder
data=json.loads((P/'data.json').read_text(encoding='utf-8'));train=data['train'];held=data['held_out'];tok=runtime.tokenizer;st=source._tokenizer
bos,user,assistant,eos=[tok.token_to_id(t) for t in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
head_params=list(decoder.status_hidden.parameters())+list(decoder.status_output.parameters())
protocol=dict(parent_sha256=record['sha256'],known_rehearsal_before_new=True,known_rehearsal_exact=59,
 train_n=len(train),held_n=len(held),trainable_parameters=sum(p.numel() for p in head_params),
 trainable='Native conditional readout; backbone retained after actual known-example rehearsal',
 input='Decoder hidden state plus four packed role states; all-T and absent status use unchanged parent output',
 objective='Vocabulary cross entropy on F/U training examples; no runtime answer lookup',
 held_used_for_training_or_selection=False,production_changed=False,max_updates=600,max_training_seconds=240)
(R/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8');print(json.dumps(dict(phase='prepared',**protocol)),flush=True)

def cache_row(row):
 enc=st.encode(row['prompt']);ids=[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+enc.ids+[st.token_to_id('[ASSISTANT]')]
 x=torch.tensor([ids]);length=torch.tensor([len(ids)]);groups=torch.tensor([source_role_groups(row['prompt'],enc)])
 pad=torch.zeros(1,len(ids),dtype=torch.bool);pad[:,:2]=True;pad[:,-1]=True;pad=torch.cat([pad,pad],1)
 prefix=[bos,user]+tok.encode(row['decoder_prompt']).ids+[assistant];gold=tok.encode(row['answer']).ids+[eos]
 target=torch.tensor([prefix+gold[:-1]]);start=len(prefix)-1
 with torch.no_grad():
  memory=torch.cat([c.represent(x,length,groups)[1] for c in source.cores],1)
  if row.get('memory_word') is not None:memory=decoder.condition_memory(memory,row['memory_word'],groups,pad)
  h=decoder.encode(target,memory,pad)[0,start:].detach().clone();parent=decoder.output(h).detach().clone()
  features=decoder.role_features(row['memory_word'],h).view(1,12).expand(len(gold),12).clone() if row.get('memory_word') is not None else h.new_zeros(len(gold),12)
 return dict(h=h,parent=parent,features=features,gold=torch.tensor(gold),status=row.get('status'),row=row)

cached=[]
for index,row in enumerate(train):
 cached.append(cache_row(row))
 if (index+1)%18==0:print(json.dumps(dict(phase='training_features_cached',examples=index+1,total=len(train))),flush=True)
@torch.no_grad()
def check(cases):
 result=[]
 for case in cases:
  z=case['parent'] if case['status']=='T' or case['row'].get('memory_word') is None else case['parent']+decoder.status_logits(case['h'],case['features'])
  result.append(bool(torch.equal(z.argmax(-1),case['gold'])))
 return result
initial=check(cached)
with torch.no_grad():
 for case in cached:
  assert torch.equal(case['parent'],case['parent']+decoder.status_logits(case['h'],case['features'])),'Initial identity failed'
learning=[c for c in cached if c['status']!='T']
h=torch.cat([c['h'] for c in learning]);p=torch.cat([c['parent'] for c in learning]);features=torch.cat([c['features'] for c in learning]);gold=torch.cat([c['gold'] for c in learning])
optimizer=torch.optim.AdamW(head_params,lr=.003,weight_decay=.001)
best=copy.deepcopy({k:v for k,v in decoder.state_dict().items() if k.startswith(('status_hidden.','status_output.'))});best_score=sum(initial);best_step=0;history=[];started=time.monotonic()
for step in range(1,601):
 if time.monotonic()-started>240 or (R/'STOP').exists():break
 batch=torch.randint(len(gold),(min(192,len(gold)),));z=p[batch]+decoder.status_logits(h[batch],features[batch]);loss=F.cross_entropy(z,gold[batch])
 optimizer.zero_grad(set_to_none=True);loss.backward();torch.nn.utils.clip_grad_norm_(head_params,1.,error_if_nonfinite=True);optimizer.step()
 if step%25:continue
 hits=check(cached);score=sum(hits);entry=dict(step=step,loss=round(float(loss.detach()),6),training=score,total=len(train),by_status={s:sum(ok for c,ok in zip(cached,hits) if c['status']==s) for s in ('T','F','U')},seconds=round(time.monotonic()-started,1))
 if score>=best_score:
  best=copy.deepcopy({k:v for k,v in decoder.state_dict().items() if k.startswith(('status_hidden.','status_output.'))});best_score=score;best_step=step
 history.append(entry);(R/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8');print(json.dumps(entry),flush=True)
 if all(hits[i] for i,c in enumerate(cached) if c['status']!='T'):break
decoder.load_state_dict({**decoder.state_dict(),**best});guard.verify()
# Parent hidden-state paths have not been changed by training the readout.
for name,value in old.state_dict().items():assert torch.equal(value,decoder.state_dict()[name]),name
held_cached=[cache_row(row) for row in held];held_hits=check(held_cached)
before_hits=[bool(torch.equal(c['parent'].argmax(-1),c['gold'])) for c in held_cached]
anchors=json.loads((W/'consolidation-20261024-v1/protected-8.json').read_text(encoding='utf-8'))[:48]
core=[r for r in json.loads((W/'language-foundation-20261024-v1/dataset.json').read_text(encoding='utf-8'))['train'] if r['stage']==0]
protected=[dict(r,decoder_prompt=r['prompt']) for r in anchors+core]
protected.extend(row for row,ok in zip(train,initial) if ok)
protected_cached=[cache_row(row) for row in protected];protected_hits=check(protected_cached);assert all(protected_hits)
cp={**base,'format':'tsi_ternary_readout_direct_v1','generator_weights':copy.deepcopy(decoder.state_dict()),'status_width':128,'parent_checkpoint_sha256':record['sha256']}
target=R/'candidate.pt';torch.save(cp,target);sha=hashlib.sha256(target.read_bytes()).hexdigest()
reader=ConversationFrameReader(W/'language-foundation-20261024-v1/history-memory-2/reader.pt');conversation=PackedMemoryConversation(runtime,reader,guard)
actual=[]
for index,row in enumerate(held[:6]):
 state=fresh_state();state['turns']=[dict(user=row['source'],assistant='Przyjąłem informację.')]
 state.pop('relational');state['packed_relational_memory']=encode([{'source':row['source']}],[dict(actor='T',relation='T',object='T',value=row['status'])])
 start=time.monotonic();reply,updated=conversation.reply(row['question'],state,max_new_tokens=64)
 item=dict(case=index,status=row['status'],question=row['question'],expected=row['answer'],answer=reply['answer'],exact=reply['answer']==row['answer'],input_used=reply['unified_conversation']['packed_memory']['truth_conditioning_used'],seconds=round(time.monotonic()-start,3))
 assert item['input_used'];actual.append(item);print(json.dumps(dict(phase='actual_conversation',**item),ensure_ascii=False),flush=True)
 (R/'actual-conversations.json').write_text(json.dumps(actual,ensure_ascii=False,indent=2),encoding='utf-8')
result=dict(**protocol,checkpoint='candidate.pt',sha256=sha,parameters=sum(p.numel() for p in source.parameters())+sum(p.numel() for p in decoder.parameters()),checkpoint_MB=round(target.stat().st_size/1e6,3),
 selected_step=best_step,training_before=sum(initial),training_after=best_score,training_total=len(train),
 held_before=sum(before_hits),held_after=sum(held_hits),held_total=len(held),held_by_status={s:sum(ok for c,ok in zip(held_cached,held_hits) if c['status']==s) for s in ('T','F','U')},
 protected_exact=sum(protected_hits),protected_total=len(protected_hits),actual_exact=sum(r['exact'] for r in actual),actual_total=len(actual),
 parent_backbone_unchanged=True,frozen_rules_unchanged=guard.verify(),elapsed_seconds=round(time.monotonic()-started,1))
(R/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
