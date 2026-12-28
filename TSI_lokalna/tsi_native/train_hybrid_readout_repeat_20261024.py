"""Teach the neural truth readout with rejected/unknown source content withheld."""
from pathlib import Path
import copy,hashlib,json,random,time,torch
from torch.nn import functional as F
from ternary_readout_decoder import restore_readout
from source_role_groups import source_role_groups
from ternary_memory_word import pack
from unified_conversation import fresh_state
from adaptive_conversation_context import build_prompt
W=Path(__file__).resolve().parent;R=W/'hybrid-memory-20261024'/'trained-readout-v2';R.mkdir(parents=True,exist_ok=True)
assert not (R/'protocol.json').exists(),'Keep previous run'
torch.set_num_threads(2);torch.manual_seed(241026)
P=W/'hybrid-memory-20261024/trained-readout';parent=json.loads((P/'result.json').read_text());cp=torch.load(P/parent['checkpoint'],map_location='cpu',weights_only=True)
runtime,guard=restore_readout(cp);source=runtime.encoders.eval().requires_grad_(False);decoder=runtime.decoder.eval().requires_grad_(False)
decoder.status_hidden.requires_grad_(True);decoder.status_output.requires_grad_(True)
tok=runtime.tokenizer;st=source._tokenizer;bos,user,assistant,eos=[tok.token_to_id(t) for t in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
params=list(decoder.status_hidden.parameters())+list(decoder.status_output.parameters())
old_weights={k:v.detach().clone() for k,v in decoder.state_dict().items() if not k.startswith(('status_hidden.','status_output.'))}
answers={'F':'Ta informacja została odrzucona.','U':'Potrzebuję potwierdzenia tej informacji.'}
rows=[]
for question in ['Jaki kolor ma plecak Oli?','Jakiego koloru jest rower Marka?','Co wiadomo o książce Anny?','Czy informacja jest potwierdzona?', 'Jaki kolor ma plecak Piotra?', 'Jaki kolor ma plecak Katarzyny?', 'Jaki kolor ma plecak Tomasza?', 'Jaki kolor ma plecak Zofii?', 'Jakiego koloru jest rower Adama?', 'Jakiego koloru jest rower Doroty?', 'Co wiadomo o książce Pawła?', 'Co wiadomo o książce Barbary?']:
 prompt,_=build_prompt(fresh_state(),question,'relation',tok)
 for other in ('T','U'):
  for value in ('F','U'):
   states=dict(actor=other,relation=other,object=other,value=value)
   rows.append(dict(prompt=prompt,decoder_prompt=prompt,word=pack(0,states),answer=answers[value],status=value,withheld=True))
# Retain training supervision of the previous source-present F/U interface.
data=json.loads((W/'ternary-memory-rehearsal-20261024/data.json').read_text(encoding='utf-8'))
for row in data['train']:
 if row['status']!='T':rows.append(dict(prompt=row['prompt'],decoder_prompt=row['decoder_prompt'],word=row['memory_word'],answer=row['answer'],status=row['status'],withheld=False))
(R/'protocol.json').write_text(json.dumps(dict(parent_sha256=parent['sha256'],train_examples=len(rows),withheld_examples=48,
 trainable='Only neural status_hidden/status_output; existing encoders, generator and logical matrices frozen',
 held_used_for_training=False,all_T_or_absent_status_bypass_unchanged=True,source_content_not_reintroduced=True,
 max_steps=500,max_seconds=180,production_changed=False),indent=2),encoding='utf-8')

def cache(row):
 enc=st.encode(row['prompt']);ids=[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+enc.ids+[st.token_to_id('[ASSISTANT]')]
 x=torch.tensor([ids]);length=torch.tensor([len(ids)]);groups=torch.tensor([source_role_groups(row['prompt'],enc)])
 pad=torch.zeros(1,len(ids),dtype=torch.bool);pad[:,:2]=True;pad[:,-1]=True;pad=torch.cat([pad,pad],1)
 prefix=[bos,user]+tok.encode(row['decoder_prompt']).ids+[assistant];gold=tok.encode(row['answer']).ids+[eos]
 with torch.no_grad():
  memory=torch.cat([c.represent(x,length,groups)[1] for c in source.cores],1)
  if not row['withheld']:memory=decoder.condition_memory(memory,row['word'],groups,pad)
  h=decoder.encode(torch.tensor([prefix+gold[:-1]]),memory,pad)[0,len(prefix)-1:].clone()
  base=decoder.output(h).clone();feature=decoder.role_features(row['word'],h).view(1,12).expand(len(gold),12).clone()
 return dict(h=h,base=base,feature=feature,gold=torch.tensor(gold),row=row)
cached=[cache(row) for row in rows]
h=torch.cat([c['h'] for c in cached]);base=torch.cat([c['base'] for c in cached]);features=torch.cat([c['feature'] for c in cached]);gold=torch.cat([c['gold'] for c in cached])
@torch.no_grad()
def score():return sum(torch.equal((c['base']+decoder.status_logits(c['h'],c['feature'])).argmax(-1),c['gold']) for c in cached)
initial=score();best_score=initial;best_step=0;best=copy.deepcopy(decoder.state_dict());optimizer=torch.optim.AdamW(params,lr=.001,weight_decay=.001);started=time.monotonic();history=[]
for step in range(1,501):
 if time.monotonic()-started>180 or (R/'STOP').exists():break
 indices=torch.randint(len(gold),(min(256,len(gold)),));logits=base[indices]+decoder.status_logits(h[indices],features[indices]);loss=F.cross_entropy(logits,gold[indices])
 optimizer.zero_grad(set_to_none=True);loss.backward();torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True);optimizer.step()
 if step%25:continue
 n=score();item=dict(step=step,teacher_prefix_exact=n,total=len(rows),loss=round(float(loss.detach()),6));history.append(item);print(json.dumps(item),flush=True)
 if n>=best_score:best_score=n;best_step=step;best=copy.deepcopy(decoder.state_dict())
 if n==len(rows):break
decoder.load_state_dict(best)
for key,value in old_weights.items():assert torch.equal(value,decoder.state_dict()[key]),key
guard.verify();cp={**cp,'generator_weights':copy.deepcopy(decoder.state_dict()),'parent_checkpoint_sha256':parent['sha256']};target=R/'candidate.pt';torch.save(cp,target)
actual=[]
for name in ('Ewy','Kuby','Heleny','Ireny','Leona'):
 prompt,_=build_prompt(fresh_state(),f'Jaki kolor ma plecak {name}?','relation',tok)
 for other,value in [('T','F'),('T','U'),('U','U')]:
  word=pack(0,dict(actor=other,relation=other,object=other,value=value));answer=runtime.answer(prompt,decoder_text=prompt,readout_word=word,max_new_tokens=64)
  item=dict(name=name,status=value,other_roles=other,expected=answers[value],answer=answer['text'],exact=answer['text']==answers[value]);actual.append(item);print(json.dumps(item,ensure_ascii=False),flush=True)
result=dict(parent_sha256=parent['sha256'],checkpoint='candidate.pt',sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
 teacher_prefix_before=initial,teacher_prefix_after=best_score,teacher_prefix_total=len(rows),selected_step=best_step,
 actual_exact=sum(r['exact'] for r in actual),actual_total=len(actual),actual=actual,old_backbone_unchanged=True,
 frozen_rules_unchanged=True,all_T_or_absent_status_path_unchanged=True,production_changed=False,
 repeated_control_before=parent['actual_exact'],repeated_control_after=sum(r['exact'] for r in actual[:9]),repeated_control_total=9,
 fresh_names_exact=sum(r['exact'] for r in actual[9:]),fresh_names_total=6,
 qualifies_without_repeated_control_regression=sum(r['exact'] for r in actual[:9])>=parent['actual_exact'],
 parameters=sum(p.numel() for p in source.parameters())+sum(p.numel() for p in decoder.parameters()),checkpoint_MB=round(target.stat().st_size/1e6,3))
(R/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8');(R/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in result.items() if k!='actual'}),flush=True)
