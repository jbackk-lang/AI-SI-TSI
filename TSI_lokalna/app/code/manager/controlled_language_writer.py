"""Small conditional writer experiment. Synthetic teacher; held-out combinations; no active core changes."""
from pathlib import Path
import itertools,json,random,hashlib
import torch
from torch import nn
from language_matrix_layers import SentenceMatrixController
ROOT=Path(__file__).parent

def dataset():
 rows=[]
 for alias,include,negation,order,verbset in itertools.product(range(4),range(2),range(2),range(2),range(2)):
  acc=['pokrywkę','dekiel','wieko','dno'][alias];gen=['pokrywki','dekla','wieka','dna'][alias]
  positive=bool(include)^bool(negation)
  choices=[['dodaj','uwzględnij'],['pomiń','usuń']]
  negatives=[['dodawaj','uwzględniaj'],['pomijaj','usuwaj']]
  verb=(negatives if negation else choices)[0 if positive else 1][verbset]
  phrase=('nie ' if negation else '')+verb
  text=(phrase+' '+(gen if negation else acc)) if not order else ((gen if negation else acc)+' '+phrase)
  features=[int(alias==i) for i in range(4)]+[include,negation,order,verbset]
  rows.append(dict(features=features,text=text,constraints={'bottom' if alias==3 else 'top':bool(include)},split='test' if (alias+3*include+negation+order+verbset)%5==0 else 'train'))
 return rows

class Writer(nn.Module):
 def __init__(self,vocab):
  super().__init__();self.embedding=nn.Embedding(vocab,24);self.condition=nn.Linear(8,48);self.gru=nn.GRU(24,48,batch_first=True);self.head=nn.Linear(48,vocab)
 def forward(self,x,features):
  y,_=self.gru(self.embedding(x),torch.tanh(self.condition(features)).unsqueeze(0));return self.head(y)

def decode(model,features,vocab):
 ids=[1]
 with torch.no_grad():
  for _ in range(8):
   nxt=int(model(torch.tensor([ids]),torch.tensor([features],dtype=torch.float32))[0,-1].argmax())
   if nxt==2:break
   ids.append(nxt)
 return ' '.join(vocab[i] for i in ids[1:])

def evaluate(model,rows,vocab):
 controller=SentenceMatrixController();out=[]
 for row in rows:
  text=decode(model,row['features'],vocab);parsed=controller.analyze(text)
  ok=parsed['status']=='analyzed' and parsed['constraints']==row['constraints']
  out.append(dict(split=row['split'],expected=row['text'],generated=text,exact=text==row['text'],meaning_preserved=ok,status='verified' if ok else 'generation_rejected'))
 return dict(total=len(out),exact=sum(x['exact'] for x in out),meaning_preserved=sum(x['meaning_preserved'] for x in out),cases=out)

def train(outdir):
 torch.manual_seed(20261017);torch.set_num_threads(1);random.seed(20261017)
 rows=dataset();vocab=['<pad>','<bos>','<eos>']+sorted({w for r in rows for w in r['text'].split()});index={w:i for i,w in enumerate(vocab)}
 model=Writer(len(vocab));baseline=evaluate(model,[r for r in rows if r['split']=='test'],vocab)
 training=[r for r in rows if r['split']=='train'];seq=[[1]+[index[w] for w in r['text'].split()]+[2] for r in training];length=max(map(len,seq))-1
 x=torch.tensor([s[:-1]+[0]*(length-len(s)+1) for s in seq]);y=torch.tensor([s[1:]+[0]*(length-len(s)+1) for s in seq]);f=torch.tensor([r['features'] for r in training],dtype=torch.float32)
 opt=torch.optim.Adam(model.parameters(),lr=.015)
 for epoch in range(1,1201):
  opt.zero_grad();loss=nn.functional.cross_entropy(model(x,f).reshape(-1,len(vocab)),y.flatten(),ignore_index=0);loss.backward();opt.step()
  if float(loss.detach())<.001:break
 report=dict(schema='tsi.controlled_writer_experiment/1',seed=20261017,epochs=epoch,training_loss=float(loss.detach()),parameters=sum(p.numel() for p in model.parameters()),baseline_test=baseline,train=evaluate(model,training,vocab),test=evaluate(model,[r for r in rows if r['split']=='test'],vocab),limits='Synthetic controlled Polish imperatives, compositional split only; not a full language model, no audio/TTS, not deployed to active TSI. Test was not used for stopping.')
 outdir.mkdir(parents=True,exist_ok=True);torch.save(dict(state_dict=model.state_dict(),vocab=vocab,feature_schema=['top_pokrywka','top_dekiel','top_wieko','bottom_dno','include','negation','object_first','verb_variant']),outdir/'writer.pt');(outdir/'dataset.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8');(outdir/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps({k:({q:v[q] for q in ['total','exact','meaning_preserved']} if k in ['baseline_test','train','test'] else v) for k,v in report.items()},ensure_ascii=False))
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=ROOT/'writer_experiment');args=p.parse_args();train(args.out)
