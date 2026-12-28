"""Controlled Polish quantity communication: neural reader and writer, rule-based semantic audit.
Explicit synthetic grammar. No claim of free-language understanding or voice synthesis.
"""
from pathlib import Path
import argparse,hashlib,itertools,json,random,copy,time,re
import torch
from torch import nn
ROOT=Path(__file__).parent
ENTITIES=[
 ('radius','promień','promienia',['cm','m','mm']),
 ('height','wysokość','wysokości',['cm','m','mm']),
 ('side','bok','boku',['cm','m','mm']),
 ('mass','masa','masy',['g','kg','mg']),
 ('speed','prędkość','prędkości',['m/s','km/h','cm/s']),
 ('volume','objętość','objętości',['l','ml','m³']),
 ('time','czas','czasu',['s','min','h']),
 ('area','pole','pola',['cm²','m²','mm²'])]
UNITS=sorted({u for e in ENTITIES for u in e[3]});VALUES=['<missing>','2','3','7','12'];MODES=['statement','question','clarification','denied_statement']
SIZES=[len(ENTITIES),len(VALUES),len(UNITS),len(MODES),2]

def semantic(slots):
 e,v,u,m,s=slots
 return dict(entity=ENTITIES[e][0],value=None if v==0 else int(VALUES[v]),unit=UNITS[u],mode=MODES[m])

def teacher(slots):
 e,v,u,m,s=slots;_,nom,gen,_=ENTITIES[e];unit=UNITS[u]
 if m==3:return f'{nom} nie wynosi {VALUES[v]} {unit} .' if s==0 else f'wartość {gen} nie jest równa {VALUES[v]} {unit} .'
 if m==0:return f'{nom} wynosi {VALUES[v]} {unit} .' if s==0 else f'wartość {gen} to {VALUES[v]} {unit} .'
 if m==1:return f'ile wynosi {nom} w {unit} ?' if s==0 else f'jaka jest wartość {gen} w {unit} ?'
 return f'brakuje {gen} . podaj {nom} w {unit} .' if s==0 else f'podaj wartość {gen} w {unit} .'

def parse(text):
 """Separate closed grammar, checks unknown content and physical dimension, never drops conditions."""
 # Normalize presentation only; retain every word, number, unit and operator.
 t=' '.join(re.sub(r'([.?!])',r' \1 ',text.casefold()).split())
 matches=[]
 for e,(_,nom,gen,units) in enumerate(ENTITIES):
  patterns=[(rf'{re.escape(nom)} nie wynosi (2|3|7|12) (\S+) \.',3,0),
   (rf'wartość {re.escape(gen)} nie jest równa (2|3|7|12) (\S+) \.',3,1),
   (rf'{re.escape(nom)} wynosi (2|3|7|12) (\S+) \.',0,0),
   (rf'wartość {re.escape(gen)} to (2|3|7|12) (\S+) \.',0,1),
   (rf'ile wynosi {re.escape(nom)} w (\S+) \?',1,0),
   (rf'jaka jest wartość {re.escape(gen)} w (\S+) \?',1,1),
   (rf'brakuje {re.escape(gen)} \. podaj {re.escape(nom)} w (\S+) \.',2,0),
   (rf'podaj wartość {re.escape(gen)} w (\S+) \.',2,1)]
  for pattern,mode,style in patterns:
   match=re.fullmatch(pattern,t)
   if match:
    unit=match.group(2 if mode in (0,3) else 1)
    if unit not in units:continue
    value=VALUES.index(match.group(1)) if mode in (0,3) else 0
    matches.append([e,value,UNITS.index(unit),mode,style])
 return {'status':'analyzed','slots':matches[0],'meaning':semantic(matches[0])} if len(matches)==1 else {'status':'needs_clarification','meaning':None}

def dataset():
 rows=[]
 for e,item in enumerate(ENTITIES):
  for ui,unit in enumerate(item[3]):
   for mode in range(4):
    for value in (range(1,5) if mode in (0,3) else [0]):
     for style in range(2):
      slots=[e,value,UNITS.index(unit),mode,style]
      # Frozen compositional split. Every word and slot label appears in train.
      bucket=(e*7+ui*3+mode*11+value*2+style*5)%10
      split='test' if bucket in (0,1) else 'validation' if bucket in (2,3) else 'train'
      rows.append(dict(id=len(rows),slots=slots,text=teacher(slots),meaning=semantic(slots),split=split))
 return rows

def features(slots):return [int(slots[j]==i) for j,size in enumerate(SIZES) for i in range(size)]

class Communicator(nn.Module):
 def __init__(self,vocab_size):
  super().__init__();self.embedding=nn.Embedding(vocab_size,32,padding_idx=0);self.condition=nn.Linear(sum(SIZES),80);self.writer=nn.GRU(112,80,batch_first=True);self.output=nn.Linear(80,vocab_size);self.reader=nn.GRU(32,80,batch_first=True);self.slots=nn.ModuleList(nn.Linear(80,size) for size in SIZES)
 def write(self,tokens,condition):
  context=torch.tanh(self.condition(condition));inputs=torch.cat([self.embedding(tokens),context[:,None,:].expand(-1,tokens.shape[1],-1)],-1)
  y,_=self.writer(inputs,context.unsqueeze(0));return self.output(y)
 def read(self,tokens,lengths):
  packed=nn.utils.rnn.pack_padded_sequence(self.embedding(tokens),lengths.cpu(),batch_first=True,enforce_sorted=False);_,h=self.reader(packed);return [head(h[-1]) for head in self.slots]

def batch(rows,index):
 seq=[[1]+[index[w] for w in r['text'].split()]+[2] for r in rows];length=max(map(len,seq));tokens=torch.tensor([s+[0]*(length-len(s)) for s in seq]);return tokens,torch.tensor([len(s) for s in seq]),torch.tensor([features(r['slots']) for r in rows],dtype=torch.float32),torch.tensor([r['slots'] for r in rows])

def generate(model,condition,vocab):
 ids=torch.ones((len(condition),1),dtype=torch.long);done=torch.zeros(len(condition),dtype=torch.bool)
 with torch.no_grad():
  for _ in range(18):
   nextid=model.write(ids,condition)[:,-1].argmax(-1);nextid[done]=0;ids=torch.cat([ids,nextid[:,None]],1);done|=nextid==2
   if bool(done.all()):break
 out=[]
 for seq in ids.tolist():
  words=[]
  for i in seq[1:]:
   if i==2:break
   words.append(vocab[i])
  out.append(' '.join(words))
 return out

def evaluate(model,rows,vocab,index):
 model.eval();tokens,lengths,condition,slots=batch(rows,index)
 with torch.no_grad():pred=torch.stack([x.argmax(-1) for x in model.read(tokens,lengths)],1)
 texts=generate(model,condition,vocab);cases=[]
 for r,guess,rs in zip(rows,texts,pred.tolist()):
  parsed=parse(guess);valid=parsed['status']=='analyzed' and parsed['meaning']==r['meaning']
  cases.append(dict(id=r['id'],expected=r['text'],generated=guess,exact=guess==r['text'],meaning_preserved=valid,reader_slots_correct=rs==r['slots'],reader_meaning_correct=semantic(rs)==r['meaning'],status='verified' if valid else 'generation_rejected'))
 return dict(total=len(cases),exact=sum(c['exact'] for c in cases),meaning_preserved=sum(c['meaning_preserved'] for c in cases),reader_meaning_correct=sum(c['reader_meaning_correct'] for c in cases),reader_slots_correct=sum(c['reader_slots_correct'] for c in cases),cases=cases)

def run(seed,outdir,epochs=1000):
 torch.set_num_threads(1);torch.manual_seed(seed);random.seed(seed);rows=dataset();vocab=['<pad>','<bos>','<eos>']+sorted({w for r in rows for w in r['text'].split()});index={w:i for i,w in enumerate(vocab)}
 groups={s:[r for r in rows if r['split']==s] for s in ['train','validation','test']}
 assert set(w for r in rows for w in r['text'].split())<=set(w for r in groups['train'] for w in r['text'].split())
 assert all(parse(r['text']).get('meaning')==r['meaning'] for r in rows)
 outdir.mkdir(parents=True,exist_ok=True);(outdir/'dataset.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
 model=Communicator(len(vocab));opt=torch.optim.Adam(model.parameters(),lr=.008);initial=evaluate(model,groups['test'],vocab,index);tokens,lengths,condition,slots=batch(groups['train'],index)
 history=[];best=-1;best_state=None;stale=0;start=time.time()
 for epoch in range(1,epochs+1):
  model.train();opt.zero_grad();logits=model.write(tokens[:,:-1],condition);writing=nn.functional.cross_entropy(logits.reshape(-1,len(vocab)),tokens[:,1:].reshape(-1),ignore_index=0);reading=sum(nn.functional.cross_entropy(x,slots[:,j]) for j,x in enumerate(model.read(tokens,lengths)));loss=writing+reading;loss.backward();nn.utils.clip_grad_norm_(model.parameters(),2);opt.step()
  if epoch%25==0:
   val=evaluate(model,groups['validation'],vocab,index);score=val['meaning_preserved']+val['reader_meaning_correct'];history.append(dict(epoch=epoch,loss=float(loss.detach()),validation_writer=val['meaning_preserved'],validation_reader=val['reader_meaning_correct'],total=val['total']))
   if score>best:best=score;best_state=copy.deepcopy(model.state_dict());stale=0
   else:stale+=1
   print(json.dumps(dict(seed=seed,**history[-1])),flush=True)
   # Stop only on validation or training resource cap; never select using test.
   if score==2*val['total'] or stale>=8:break
 model.load_state_dict(best_state);report=dict(schema='tsi.quantity_communication/2',seed=seed,epochs=epoch,parameters=sum(p.numel() for p in model.parameters()),seconds=round(time.time()-start,2),initial_test=initial,history=history,**{s:evaluate(model,rs,vocab,index) for s,rs in groups.items()},scope='Authored closed grammar, eight quantities, three compatible units each, four values; statement/question/clarification/denied statement, two phrasings. Same vocabulary across splits, held-out combinations only. Independent formal semantic audit is closed-grammar, not general Polish. No unit conversion, audio or active-core deployment.')
 torch.save(dict(state_dict=model.state_dict(),vocab=vocab,sizes=SIZES,entities=ENTITIES,values=VALUES,units=UNITS),outdir/'communicator.pt');(outdir/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(dict(seed=seed,**{s:{k:report[s][k] for k in ['total','exact','meaning_preserved','reader_meaning_correct']} for s in groups})),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--seed',type=int,default=17);p.add_argument('--epochs',type=int,default=1000);p.add_argument('--out',type=Path,default=ROOT/'quantity_experiment_v2/seed17');a=p.parse_args();run(a.seed,a.out,a.epochs)
