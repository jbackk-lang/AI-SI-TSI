from pathlib import Path
import sys,json,time,random,hashlib,collections,os
W=Path(__file__).resolve().parent;sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
import torch
from torch.nn import functional as F
from tokenizers import Tokenizer
from native_generator import Generator
R=W/'native-language-foundation-20261023';R.mkdir(exist_ok=True)
if (R/'protocol.json').exists():raise RuntimeError('Preserve existing run')
seed=20261023;torch.manual_seed(seed);rng=random.Random(seed);torch.set_num_threads(min(4,max(1,(os.cpu_count() or 2)//2)))
device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
cp=torch.load(W/'joint-rehearsal-protected-v1/candidate.pt',weights_only=True,map_location='cpu');tok=Tokenizer.from_str(cp['tokenizer_json']);tokenizer_json=cp['tokenizer_json'];del cp
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ('[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]')]
config={'vocab':tok.get_vocab_size(),'width':256,'layers':4,'heads':4,'context':384};model=Generator(**config).to(device)
D=W/'language-foundation-20261023';dictionary=json.loads((D/'train.json').read_text(encoding='utf-8'));dict_dev=json.loads((D/'dev.json').read_text(encoding='utf-8'));dict_test=json.loads((D/'test.json').read_text(encoding='utf-8'))
old=json.loads((W/'open-dialogue-2026-10-21/generalization-2026-10-22-v1/report.json').read_text(encoding='utf-8'))
anchors=[{'prompt':r['prompt'],'answer':r['expected'],'kind':'legacy'} for r in old['final_outputs'] if r['error']==0]
names=[('Ania','Ani'),('Ola','Oli'),('Tomek','Tomka'),('Adam','Adama'),('Ewa','Ewy'),('Marta','Marty'),('Karolina','Karoliny'),('Piotr','Piotra'),('Jan','Jana'),('Zofia','Zofii'),('Paweł','Pawła'),('Iga','Igi')]
colors=['czerwony','niebieski','zielony','żółty','czarny','biały','szary','fioletowy']
locations=[('w szufladzie','do szuflady'),('w torbie','do torby'),('w kieszeni','do kieszeni'),('na stole','na stół'),('w szafie','do szafy'),('na półce','na półkę')]
objects=['Klucz','Telefon','Portfel','Notes','List'];days=['poniedziałek','wtorek','środę','czwartek','piątek','sobotę','niedzielę'];events=[('Spotkanie','spotkania'),('Zebranie','zebrania'),('Narada','narady')]
frames={'train':[],'dev':[],'test':[]}
def add(frame,prompt,answer,reserved=False):
 code=hashlib.sha256(json.dumps(frame,ensure_ascii=False).encode()).hexdigest();bucket=int(code[:8],16)%10;split='test' if reserved or bucket==9 else 'dev' if bucket==8 else 'train'
 frames[split].append({'prompt':prompt,'answer':answer,'frame':frame,'kind':'compositional'})
for name,gen in names:
 for color in colors:
  for style in range(3):
   questions=[f'Tekst: {name} ma {color} plecak. Pytanie: Jakiego koloru jest plecak {gen}?',f'{name} ma {color} plecak. Jaki kolor ma plecak {gen}?',f'Informacja: {name} ma {color} plecak. Podaj kolor plecaka {gen}.']
   add(['color',name,color],questions[style],f'Plecak {gen} jest {color}.',name=='Ola' and color=='niebieski')
for obj in objects:
 for before,_ in locations:
  for after,direction in locations:
   if before==after:continue
   for style in range(3):
    q=[f'Tekst: {obj} był {before}, potem trafił {direction}. Gdzie jest teraz?',f'{obj} początkowo był {before}. Teraz jest {after}. Podaj aktualne miejsce.',f'{obj} był {before}. Przeniesiono go {direction}. Gdzie znajduje się po przeniesieniu?'][style]
    add(['location',obj,before,after],q,f'{obj} jest teraz {after}.',obj=='Klucz' and before=='w szufladzie' and after=='w kieszeni')
for _ in range(5000):
 event,gen=rng.choice(events);day=rng.choice(days);a,b=rng.sample(range(7,22),2);style=rng.randrange(3)
 q=[f'Tekst: {event} jest w {day} o {a}. Poprawka: o {b}. Podaj aktualną godzinę.',f'{event} odbędzie się w {day} o {a}. Zmieniono godzinę na {b}. O której teraz?',f'{event} miało termin w {day} o {a}. Nowa godzina: {b}. Jaka godzina obowiązuje?'][style]
 # Use a gender-neutral second phrasing for feminine event names.
 if event=='Narada' and style==2:q=f'Poprzedni termin narady: w {day} o {a}. Nowa godzina: {b}. Jaka godzina obowiązuje?'
 add(['time',event,day,a,b],q,f'Aktualna godzina {gen} to {b}.',event=='Spotkanie' and day=='sobotę' and a==10 and b==14)
# De-duplicate examples while retaining frame-disjoint splits.
for split in frames:frames[split]=list({r['prompt']:r for r in frames[split]}.values())
keys={s:{json.dumps(r['frame'],ensure_ascii=False) for r in rows} for s,rows in frames.items()};assert not keys['train']&keys['dev'] and not keys['train']&keys['test']
for split,rows in frames.items():(R/('frames-'+split+'.json')).write_text(json.dumps(rows,ensure_ascii=False),encoding='utf-8')
def pack(row,plain=False):
 if plain:
  seq=[bos]+tok.encode(row['lemma']+' — '+row['answer']).ids+[eos];x,y=seq[:-1],seq[1:]
 else:
  prefix=[bos,user]+tok.encode(row['prompt']).ids+[assistant];target=tok.encode(row['answer']).ids+[eos];seq=prefix+target;x,y=seq[:-1],[-100]*(len(prefix)-1)+target
 if len(seq)>config['context']:return None
 return x,y
pools={'frames':frames['train'],'dictionary':dictionary,'language':[r for r in dictionary if r['kind']=='definition_learning'],'legacy':anchors}
packed={}
for kind,rows in pools.items():
 buckets=collections.defaultdict(list)
 for row in rows:
  entry=pack(row,plain=kind=='language')
  if entry is not None:buckets[len(entry[0])//32].append(entry)
 packed[kind]=list(buckets.values());assert packed[kind]
def batch(rows):
 n=max(len(p[0]) for p in rows);x=torch.full((len(rows),n),pad,dtype=torch.long,device=device);y=torch.full((len(rows),n),-100,dtype=torch.long,device=device)
 for i,(a,b) in enumerate(rows):x[i,:len(a)]=torch.tensor(a,device=device);y[i,:len(b)]=torch.tensor(b,device=device)
 return x,y
def objective(rows):
 x,y=batch(rows);return F.cross_entropy(model(x).flatten(0,1),y.flatten(),ignore_index=-100)
dev_rows=[p for r in frames['dev'][:24]+dict_dev[:24]+anchors[:8] if (p:=pack(r)) is not None]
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
protocol={'initialization':'All language-model weights random; own existing tokenizer; no external model','architecture':config,'parameters':sum(p.numel() for p in model.parameters()),'trainable_parameters':sum(p.numel() for p in model.parameters() if p.requires_grad),'device':str(device),'threads':torch.get_num_threads(),'training_groups':{k:sum(len(b) for b in bs) for k,bs in packed.items()},'frame_splits':{s:len(r) for s,r in frames.items()},'max_steps':2000,'max_seconds':1200,'batch':8,'old_model_untouched':True,'automatic_deployment':False,'selection':'development teacher-forced loss; final answers evaluated separately'}
(R/'protocol.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(protocol),flush=True)
optimizer=torch.optim.AdamW(model.parameters(),lr=.0004,weight_decay=.01);best=evaluate();start=time.monotonic();history=[]
def save(step):
 torch.save({'format':'tsi_native_language_foundation_v1','config':config,'weights':model.state_dict(),'tokenizer_json':tokenizer_json,'step':step},R/'candidate.tmp');(R/'candidate.tmp').replace(R/'candidate.pt')
save(0)
for step in range(1,2001):
 kind=rng.choices(['frames','dictionary','language','legacy'],weights=[.4,.25,.2,.15],k=1)[0];rows=rng.choices(rng.choice(packed[kind]),k=8);model.train();loss=objective(rows)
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
probes=anchors+known+frames['test'][:12]+dict_test[:8];outputs=[]
for i,row in enumerate(probes,1):
 text=generate(row);outputs.append(dict(row,generated=text,exact=text==row['answer']));(R/'outputs.json').write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf-8')
 (R/'status.json').write_text(json.dumps({'running':True,'phase':'final_generation','checked':i,'total':len(probes)}),encoding='utf-8')
(R/'report.json').write_text(json.dumps({'protocol':protocol,'steps':step,'selected_step':selected['step'],'development_nll':best,'history':history,'outputs':outputs,'deployed':False},ensure_ascii=False,indent=2),encoding='utf-8')
(R/'status.json').write_text(json.dumps({'running':False,'completed':True,'steps':step,'selected_step':selected['step'],'exact_answers':sum(r['exact'] for r in outputs),'probes':len(outputs),'deployed':False}),encoding='utf-8')
