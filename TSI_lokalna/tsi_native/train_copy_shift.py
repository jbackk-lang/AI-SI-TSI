from pathlib import Path
import sys,time,json,copy,random,hashlib
import torch
from torch.nn import functional as F
from tokenizers import Tokenizer
from native_generator import Generator
from copy_head_shift import CopyHead
W=Path(__file__).resolve().parent;RUN=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/training/native-source-dialogue-2026-10-20')));OUT=W/'copy-artifacts';OUT.mkdir(exist_ok=True);torch.set_num_threads(2);torch.manual_seed(20261021);random.seed(20261021);started=time.perf_counter()
source=RUN/'artifacts/candidate.pt';cp=torch.load(source,weights_only=True,map_location='cpu');base=Generator(**cp['config']);base.load_state_dict(cp['weights']);base.eval()
for p in base.parameters():p.requires_grad_(False)
tok=Tokenizer.from_file(str(W/'tokenizer.json'));pad,bos,user,assistant,eos=[tok.token_to_id(x) for x in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']];data=json.loads((W/'curriculum.json').read_text(encoding='utf-8'));head=CopyHead(cp['config']['width']);cache={}
def pack(row):
 prefix=[bos,user]+tok.encode(row['prompt']).ids+[assistant];seq=prefix+tok.encode((' ' if row.get('kind') in ('source_definition','dialogue_grounded') else '')+row['answer']).ids+[eos]
 if len(seq)>cp['config']['context']:return None
 return seq[:-1],[-100]*(len(prefix)-1)+seq[len(prefix):],len(prefix)
capture={};hook=base.norm.register_forward_hook(lambda m,a,h:capture.update(hidden=h.detach()))
for split in ['train','dev']:
 cache[split]=[]
 for row in data[split]:
  p=pack(row)
  if not p:continue
  with torch.inference_mode():base(torch.tensor([p[0]]))
  cache[split].append((row,p,capture['hidden'][0].to(torch.float16)))
 print(json.dumps({'event':'cached','split':split,'rows':len(cache[split]),'seconds':round(time.perf_counter()-started,1)}),flush=True)
hook.remove();out_weight=base.output.weight.detach()
def loss(rows):
 n=max(len(p[0]) for _,p,h in rows);b=len(rows);x=torch.full((b,n),pad,dtype=torch.long);y=torch.full((b,n),-100,dtype=torch.long);hidden=torch.zeros(b,n,cp['config']['width']);prefix=[]
 for i,(_,p,h) in enumerate(rows):x[i,:len(p[0])]=torch.tensor(p[0]);y[i,:len(p[1])]=torch.tensor(p[1]);hidden[i,:len(p[0])]=h.float();prefix.append(p[2])
 logits=head(hidden,x,torch.tensor(prefix),hidden@out_weight.T);return F.nll_loss(logits.reshape(-1,cp['config']['vocab']),y.reshape(-1),ignore_index=-100)
@torch.inference_mode()
def devloss():
 head.eval();return sum(float(loss(cache['dev'][i:i+8]))*len(cache['dev'][i:i+8]) for i in range(0,len(cache['dev']),8))/len(cache['dev'])
baseline=devloss();best=baseline;weights=copy.deepcopy(head.state_dict());opt=torch.optim.AdamW(head.parameters(),lr=.002,weight_decay=.001);history=[];groups={}
for row in cache['train']:groups.setdefault(row[0].get('kind','previous_instruction'),[]).append(row)
for step in range(1,301):
 head.train();chosen=[random.choice(groups[random.choice(list(groups))]) for _ in range(8)];value=loss(chosen);opt.zero_grad(set_to_none=True);value.backward();torch.nn.utils.clip_grad_norm_(head.parameters(),1);opt.step()
 if step%50==0:
  d=devloss();row={'step':step,'dev_loss':d,'seconds':round(time.perf_counter()-started,1)};history.append(row);print(json.dumps(row),flush=True)
  if d<best:best=d;weights=copy.deepcopy(head.state_dict());torch.save({'weights':weights,'width':cp['config']['width'],'step':step},OUT/'head.pt')
  if time.perf_counter()-started>300:break
head.load_state_dict(weights);head.eval()
@torch.inference_mode()
def generate(row):
 prefix=[bos,user]+tok.encode(row['prompt']).ids+[assistant];ids=prefix[:];generated=[];cap={};handle=base.norm.register_forward_hook(lambda m,a,h:cap.update(h=h))
 try:
  for _ in range(110):
   x=torch.tensor([ids[-cp['config']['context']:]]);base_logits=base(x);pfx=min(len(prefix),x.shape[1]);logits=head(cap['h'],x,torch.tensor([pfx]),base_logits)[0,-1];index=int(logits.argmax())
   if index==eos:break
   ids.append(index);generated.append(index)
 finally:handle.remove()
 return tok.decode(generated)
# Only development generation is used for the first copy-head assessment.
outputs=[]
for kind in ['free_dialogue','dialogue_grounded','source_definition','missing_source']:
 rows=[r for r in data['dev'] if r.get('kind')==kind][:3]
 for row in rows:outputs.append({**row,'generated':generate(row)})
report={'parameters':sum(p.numel() for p in head.parameters()),'native_parameters':sum(p.numel() for p in base.parameters()),'baseline_dev_loss':baseline,'best_dev_loss':best,'native_checkpoint_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'history':history,'development_outputs':outputs,'native_weights_frozen_for_copy_training':True,'deployed':False,'seconds':round(time.perf_counter()-started,1)};(OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in report.items() if k not in ['history','development_outputs']}),flush=True)
