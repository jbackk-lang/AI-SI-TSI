from pathlib import Path
import time,json,hashlib,copy,random,os
os.environ['OMP_NUM_THREADS']='2';os.environ['MKL_NUM_THREADS']='2'
import torch
from torch.nn import functional as F
from tokenizers import Tokenizer
from native_generator import Generator
W=Path(__file__).resolve().parent;SOURCE=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/training/native-language-2026-10-18/candidate.pt')));out=W/'artifacts';out.mkdir(exist_ok=True)
if (out/'report.json').exists():raise RuntimeError('Completed training run must not be overwritten')
torch.set_num_threads(2);torch.manual_seed(20261020);random.seed(20261020);started=time.perf_counter();device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
tok=Tokenizer.from_file(str(W/'tokenizer.json'));pad,bos,user,assistant,eos=[tok.token_to_id(x) for x in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']];cp=torch.load(SOURCE,map_location='cpu',weights_only=True);config=dict(cp['config']);config['context']=512;model=Generator(**config);weights=cp['weights'];position=model.position.weight.detach().clone();position[:weights['position.weight'].shape[0]]=weights['position.weight'];weights={**weights,'position.weight':position};model.load_state_dict(weights);model.to(device)
data=json.loads((W/'curriculum.json').read_text(encoding='utf-8'))
def pack(row):
 prefix=[bos,user]+tok.encode(row['prompt']).ids+[assistant];seq=prefix+tok.encode(row['answer']).ids+[eos]
 if len(seq)>config['context']:return None
 return seq[:-1],[-100]*(len(prefix)-1)+seq[len(prefix):]
packed={k:[(r,pack(r)) for r in rows] for k,rows in data.items()};dropped={k:sum(v is None for r,v in rows) for k,rows in packed.items()};packed={k:[(r,p) for r,p in rows if p] for k,rows in packed.items()}
def batch(rows):
 n=max(len(p[0]) for _,p in rows);x=torch.full((len(rows),n),pad,dtype=torch.long,device=device);y=torch.full((len(rows),n),-100,dtype=torch.long,device=device)
 for i,(_,p) in enumerate(rows):x[i,:len(p[0])]=torch.tensor(p[0],device=device);y[i,:len(p[1])]=torch.tensor(p[1],device=device)
 return x,y
def loss(rows):
 x,y=batch(rows);return F.cross_entropy(model(x).reshape(-1,config['vocab']),y.reshape(-1),ignore_index=-100)
@torch.inference_mode()
def evaluate(split):
 model.eval();values=[]
 for i in range(0,len(packed[split]),8):values.append((float(loss(packed[split][i:i+8])),len(packed[split][i:i+8])))
 return sum(v*n for v,n in values)/max(1,sum(n for _,n in values))
@torch.inference_mode()
def outputs(rows):
 result=[];model.eval()
 for row,_ in rows:
  prefix=[bos,user]+tok.encode(row['prompt']).ids+[assistant];ids=list(prefix);generated=[]
  for _ in range(110):
   logits=model(torch.tensor([ids[-config['context']:]],device=device))[0,-1];n=int(logits.argmax())
   if n==eos:break
   generated.append(n);ids.append(n)
  text=tok.decode(generated);norm=lambda t:' '.join(t.casefold().split());result.append({**row,'generated':text,'exact':norm(text)==norm(row['answer']),'correct_citation':('['+row['expected_source']+']') in text if row.get('expected_source') else None})
 return result
baseline={k:evaluate(k) for k in ['dev','retention']};baseline_outputs=outputs(packed['test'][:6]);(out/'baseline.json').write_text(json.dumps({'loss':baseline,'outputs':baseline_outputs},ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({'event':'start','parameters':sum(p.numel() for p in model.parameters()),'device':str(device),'rows':{k:len(v) for k,v in packed.items()},'dropped':dropped,'baseline':baseline,'context':512}),flush=True)
bykind={}
for r,p in packed['train']:bykind.setdefault(r.get('kind','previous_instruction'),[]).append((r,p))
optimizer=torch.optim.AdamW(model.parameters(),lr=.0003,weight_decay=.01);history=[];best=baseline['dev'];selected=0;bestweights=copy.deepcopy(model.state_dict());stale=0
for step in range(1,1201):
 model.train();chosen=[random.choice(bykind[random.choice(list(bykind))]) for _ in range(8)];value=loss(chosen)
 if not torch.isfinite(value):raise RuntimeError('Nonfinite loss')
 optimizer.zero_grad(set_to_none=True);value.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1);optimizer.step()
 if step%50==0:
  dev=evaluate('dev');row={'step':step,'loss':float(value.detach()),'dev_loss':dev,'seconds':round(time.perf_counter()-started,1)};history.append(row);print(json.dumps(row),flush=True)
  if dev<best-.005:
   best=dev;bestweights=copy.deepcopy(model.state_dict());selected=step;stale=0;torch.save({'config':config,'weights':bestweights,'step':step},out/'best.pt')
  else:stale+=1
  if stale>=5 or (len(history)>=2 and all(v['dev_loss']>best*1.3 for v in history[-2:])):print('Stopped: development quality stopped improving.',flush=True);break
  if time.perf_counter()-started>420:print('Bounded training run completed.',flush=True);break
model.load_state_dict(bestweights);torch.save({'config':config,'weights':model.state_dict(),'step':selected},out/'candidate.pt');after={k:evaluate(k) for k in ['dev','retention']};details=outputs(packed['test']);summary={}
for kind in sorted({r.get('kind','previous_instruction') for r in details}):
 part=[r for r in details if r.get('kind','previous_instruction')==kind];summary[kind]={'exact':sum(r['exact'] for r in part),'total':len(part),'correct_citation':sum(r['correct_citation'] is True for r in part),'citations_tested':sum(r['correct_citation'] is not None for r in part)}
source=summary.get('source_definition',{});dialog=summary.get('dialogue_grounded',{});gate=source.get('exact',0)>=.9*max(1,source.get('total',0)) and dialog.get('exact',0)>=.9*max(1,dialog.get('total',0)) and after['retention']<=baseline['retention']*1.15
report={'source_checkpoint_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),'checkpoint_sha256':hashlib.sha256((out/'candidate.pt').read_bytes()).hexdigest(),'parameters':sum(p.numel() for p in model.parameters()),'context':512,'all_generator_weights_trained':True,'h512_weights_changed':False,'device':str(device),'baseline':baseline,'after':after,'selected_step':selected,'steps':step,'dropped':dropped,'test':summary,'outputs':details,'history':history,'gate_passed':gate,'deployed':False,'seconds':round(time.perf_counter()-started,1),'scope':'Own native autoregressive response generator, continued training on authored dialogues and source-conditioned responses. Not a claim of unrestricted language understanding.'};(out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in report.items() if k not in ['outputs','history']},ensure_ascii=False),flush=True)
