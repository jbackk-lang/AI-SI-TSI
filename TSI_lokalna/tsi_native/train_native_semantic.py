from pathlib import Path
import sys,json,time,random,hashlib,collections,os,re
W=Path(__file__).resolve().parent;sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
import torch
from torch.nn import functional as F
from tokenizers import Tokenizer
from native_generator import Generator
R=W/'native-language-semantic-20261023';R.mkdir(exist_ok=True)
if (R/'protocol.json').exists():raise RuntimeError('Preserve existing run')
seed=20261023;torch.manual_seed(seed);rng=random.Random(seed);torch.set_num_threads(min(4,max(1,(os.cpu_count() or 2)//2)))
device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
parent=W/'native-language-foundation-20261023'
while not (parent/'report.json').exists():
 (R/'status.json').write_text(json.dumps({'running':True,'phase':'waiting_for_parent_run'}),encoding='utf-8');time.sleep(10)
cp=torch.load(W/'joint-rehearsal-protected-v1/candidate.pt',weights_only=True,map_location='cpu');tok=Tokenizer.from_str(cp['tokenizer_json']);tokenizer_json=cp['tokenizer_json'];del cp
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ('[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]')]
config={'vocab':tok.get_vocab_size(),'width':256,'layers':4,'heads':4,'context':384};model=Generator(**config).to(device)
parent_checkpoint=torch.load(parent/'candidate.pt',weights_only=True,map_location=device);model.load_state_dict(parent_checkpoint['weights'])
D=W/'language-foundation-20261023';dictionary=json.loads((D/'train.json').read_text(encoding='utf-8'));dict_dev=json.loads((D/'dev.json').read_text(encoding='utf-8'));dict_test=json.loads((D/'test.json').read_text(encoding='utf-8'))
old=json.loads((W/'open-dialogue-2026-10-21/generalization-2026-10-22-v1/report.json').read_text(encoding='utf-8'))
anchors=[{'prompt':r['prompt'],'answer':r['expected'],'kind':'legacy'} for r in old['final_outputs'] if r['error']==0]
from semantic_curriculum import augment,facts,balanced
original={split:json.loads((parent/('frames-'+split+'.json')).read_text(encoding='utf-8')) for split in ('train','dev','test')}
frames=augment(original)
for split,rows in frames.items():(R/('frames-'+split+'.json')).write_text(json.dumps(rows,ensure_ascii=False),encoding='utf-8')
def pack(row,plain=False):
 if plain:
  seq=[bos]+tok.encode(row['lemma']+' — '+row['answer']).ids+[eos];x,y=seq[:-1],seq[1:];weights=[1.]*len(y)
 else:
  prefix=[bos,user]+tok.encode(row['prompt']).ids+[assistant];encoded=tok.encode(row['answer']);target=encoded.ids+[eos];seq=prefix+target;x,y=seq[:-1],[-100]*(len(prefix)-1)+target
  spans=[m.span() for value in facts(row) for m in re.finditer(re.escape(value),row['answer'])]
  target_weights=[6. if any(z>start and a<end for start,end in spans) else 1. for a,z in encoded.offsets]+[1.]
  weights=[0.]*(len(prefix)-1)+target_weights
 if len(seq)>config['context']:return None
 assert len(x)==len(y)==len(weights)
 return x,y,weights
pools={'color':[r for r in frames['train'] if r['frame'][0]=='color'],'location':[r for r in frames['train'] if r['frame'][0]=='location'],'time':[r for r in frames['train'] if r['frame'][0]=='time'],'two_owners':[r for r in frames['train'] if r['frame'][0]=='two_colors'],'dictionary':dictionary,'language':[r for r in dictionary if r['kind']=='definition_learning'],'legacy':anchors}
packed={}
for kind,rows in pools.items():
 buckets=collections.defaultdict(list)
 for row in rows:
  entry=pack(row,plain=kind=='language')
  if entry is not None:buckets[len(entry[0])//32].append(entry)
 packed[kind]=list(buckets.values());assert packed[kind]
def batch(rows):
 n=max(len(p[0]) for p in rows);x=torch.full((len(rows),n),pad,dtype=torch.long,device=device);y=torch.full((len(rows),n),-100,dtype=torch.long,device=device);w=torch.zeros(len(rows),n,device=device)
 for i,(a,b,c) in enumerate(rows):x[i,:len(a)]=torch.tensor(a,device=device);y[i,:len(b)]=torch.tensor(b,device=device);w[i,:len(c)]=torch.tensor(c,device=device)
 return x,y,w
def objective(rows):
 x,y,w=batch(rows);loss=F.cross_entropy(model(x).flatten(0,1),y.flatten(),ignore_index=-100,reduction='none').view_as(w)
 return (loss*w).sum()/w.sum()
dev_rows=[p for r in balanced(frames['dev'],3)+dict_dev[:24]+anchors[:8] if (p:=pack(r)) is not None]
@torch.inference_mode()
def evaluate():
 model.eval();vals=[(float(objective(dev_rows[i:i+4])),len(dev_rows[i:i+4])) for i in range(0,len(dev_rows),4)]
 return sum(v*n for v,n in vals)/sum(n for _,n in vals)
@torch.inference_mode()
def generate(row):
 ids=[bos,user]+tok.encode(row['prompt']).ids+[assistant];result=[];model.eval()
 for _ in range(min(100,config['context']-len(ids))):
  token=int(model(torch.tensor([ids],device=device))[0,-1].argmax())
  if token==eos:break
  result.append(token);ids.append(token)
 return tok.decode(result)
protocol={'initialization':'Continue own fully trained language model; balanced semantic roles and sixfold weight on factual target tokens','architecture':config,'parameters':sum(p.numel() for p in model.parameters()),'trainable_parameters':sum(p.numel() for p in model.parameters() if p.requires_grad),'device':str(device),'threads':torch.get_num_threads(),'training_groups':{k:sum(len(b) for b in bs) for k,bs in packed.items()},'frame_splits':{s:len(r) for s,r in frames.items()},'max_steps':2000,'max_seconds':1200,'batch':8,'old_model_untouched':True,'automatic_deployment':False,'selection':'development teacher-forced loss; final answers evaluated separately'}
(R/'protocol.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(protocol),flush=True)
optimizer=torch.optim.AdamW(model.parameters(),lr=.0004,weight_decay=.01);best=evaluate();start=time.monotonic();history=[]
def save(step):
 torch.save({'format':'tsi_native_language_foundation_v1','config':config,'weights':model.state_dict(),'tokenizer_json':tokenizer_json,'step':step},R/'candidate.tmp');(R/'candidate.tmp').replace(R/'candidate.pt')
save(0)
for step in range(1,2001):
 kind=rng.choices(['color','location','time','two_owners','dictionary','language','legacy'],weights=[.14,.14,.14,.13,.15,.15,.15],k=1)[0];rows=rng.choices(rng.choice(packed[kind]),k=8);model.train();loss=objective(rows)
 optimizer.zero_grad(set_to_none=True);loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1,error_if_nonfinite=True);optimizer.step()
 if step%25==0:
  row={'running':True,'step':step,'kind':kind,'nll':float(loss.detach()),'seconds':round(time.monotonic()-start,1)};(R/'status.json').write_text(json.dumps(row),encoding='utf-8');print(json.dumps(row),flush=True)
 if step%100==0:
  dev=evaluate();history.append({'step':step,'development_nll':dev})
  if dev<best:best=dev;save(step)
 if time.monotonic()-start>=1200 or (R/'STOP').exists():break
final_dev=evaluate()
if final_dev<best:best=final_dev;save(step)
selected=torch.load(R/'candidate.pt',weights_only=True,map_location=device);model.load_state_dict(selected['weights'])
known=json.loads((W/'dialogue-generalization-data-20261022.json').read_text(encoding='utf-8'))['held_out']
probes=anchors+known+balanced(frames['test'],3)+dict_test[:8];outputs=[]
for i,row in enumerate(probes,1):
 text=generate(row);outputs.append(dict(row,generated=text,exact=text==row['answer']));(R/'outputs.json').write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf-8')
 (R/'status.json').write_text(json.dumps({'running':True,'phase':'final_generation','checked':i,'total':len(probes)}),encoding='utf-8')
(R/'report.json').write_text(json.dumps({'protocol':protocol,'steps':step,'selected_step':selected['step'],'development_nll':best,'history':history,'outputs':outputs,'deployed':False},ensure_ascii=False,indent=2),encoding='utf-8')
(R/'status.json').write_text(json.dumps({'running':False,'completed':True,'steps':step,'selected_step':selected['step'],'exact_answers':sum(r['exact'] for r in outputs),'probes':len(outputs),'deployed':False}),encoding='utf-8')
