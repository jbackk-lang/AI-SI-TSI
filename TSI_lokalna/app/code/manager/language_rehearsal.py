"""Controlled rehearsal experiment: retain old imperatives while learning quantity grammar.
Both tasks are synthetic and bounded. Original TSI weights are never modified.
"""
from pathlib import Path
import argparse,copy,json,random,time
import torch
from torch import nn
from controlled_language_writer import dataset as legacy_data
from slot_copy_language import dataset as plan_data,features as plan_features,render,parse,ENTITIES,MODES
from language_matrix_layers import SentenceMatrixController
ROOT=Path(__file__).parent

def data():
 rows=[]
 for i,row in enumerate(legacy_data()):
  split=row['split'] if row['split']=='test' else 'validation' if i%7==0 else 'train'
  rows.append(dict(task='legacy',id=i,features=[1,0]+row['features']+[0]*14,text=row['text'],constraints=row['constraints'],split=split))
 for i,row in enumerate(plan_data()):rows.append(dict(task='quantity',id=i,features=[0,1]+[0]*8+plan_features(row['plan']),text=row['text'],plan=row['plan'],split=row['split']))
 return rows

class RehearsalWriter(nn.Module):
 def __init__(self,n,hidden=80):
  super().__init__();self.embedding=nn.Embedding(n,32,padding_idx=0);self.condition=nn.Linear(24,hidden);self.gru=nn.GRU(32+hidden,hidden,batch_first=True);self.output=nn.Linear(hidden,n)
 def forward(self,tokens,features):
  c=torch.tanh(self.condition(features));x=torch.cat([self.embedding(tokens),c[:,None,:].expand(-1,tokens.shape[1],-1)],-1);y,_=self.gru(x,c[None]);return self.output(y)

def decode(model,rows,vocab):
 ids=torch.ones((len(rows),1),dtype=torch.long);f=torch.tensor([r['features'] for r in rows],dtype=torch.float32);done=torch.zeros(len(rows),dtype=torch.bool)
 with torch.no_grad():
  for _ in range(18):
   nxt=model(ids,f)[:,-1].argmax(-1);nxt[done]=0;ids=torch.cat([ids,nxt[:,None]],1);done|=nxt==2
   if bool(done.all()):break
 outputs=[]
 for seq in ids.tolist():
  words=[]
  for i in seq[1:]:
   if i==2:break
   words.append(vocab[i])
  outputs.append(' '.join(words))
 return outputs

def evaluate(model,rows,vocab):
 model.eval();controller=SentenceMatrixController();cases=[]
 for row,text in zip(rows,decode(model,rows,vocab)):
  if row['task']=='legacy':
   check=controller.analyze(text);ok=check['status']=='analyzed' and check['constraints']==row['constraints']
  else:
   e,m,s=row['plan'];frame=dict(entity=ENTITIES[e][0],value='123.45' if m in (0,3) else None,unit=ENTITIES[e][3][-1],mode=MODES[m]);check=parse(render(text,frame));ok=check.get('frame')==frame
  cases.append(dict(task=row['task'],id=row['id'],expected=row['text'],generated=text,meaning_preserved=ok,exact=text==row['text']))
 return dict(total=len(rows),meaning_preserved=sum(r['meaning_preserved'] for r in cases),exact=sum(r['exact'] for r in cases),cases=cases)

def phase(model,training,validation,vocab,maxepochs=600):
 ix={w:i for i,w in enumerate(vocab)};seq=[[1]+[ix[w] for w in r['text'].split()]+[2] for r in training];length=max(map(len,seq));tokens=torch.tensor([s+[0]*(length-len(s)) for s in seq]);f=torch.tensor([r['features'] for r in training],dtype=torch.float32);opt=torch.optim.Adam(model.parameters(),lr=.008);best=-1;state=None;stale=0;history=[]
 for epoch in range(1,maxepochs+1):
  model.train();opt.zero_grad();loss=nn.functional.cross_entropy(model(tokens[:,:-1],f).reshape(-1,len(vocab)),tokens[:,1:].reshape(-1),ignore_index=0);loss.backward();nn.utils.clip_grad_norm_(model.parameters(),2);opt.step()
  if epoch%25==0:
   val=evaluate(model,validation,vocab);score=val['meaning_preserved'];history.append(dict(epoch=epoch,loss=float(loss.detach()),validation=score,total=val['total']))
   if score>best:best=score;state=copy.deepcopy(model.state_dict());stale=0
   else:stale+=1
   if score==val['total'] or stale>=6:break
 model.load_state_dict(state);return history

def run(seed,outdir,hidden=80):
 torch.set_num_threads(1);torch.manual_seed(seed);random.seed(seed);rows=data();vocab=['<pad>','<bos>','<eos>']+sorted({w for r in rows for w in r['text'].split()});groups={task:{split:[r for r in rows if r['task']==task and r['split']==split] for split in ['train','validation','test']} for task in ['legacy','quantity']}
 base=RehearsalWriter(len(vocab),hidden);first=phase(base,groups['legacy']['train'],groups['legacy']['validation'],vocab);before={task:evaluate(base,g['test'],vocab) for task,g in groups.items()};print(json.dumps(dict(seed=seed,stage='before_new_learning',**{task:{k:v[k] for k in ['total','meaning_preserved','exact']} for task,v in before.items()})),flush=True)
 report=dict(schema='tsi.language_rehearsal/1',seed=seed,hidden=hidden,parameters=sum(p.numel() for p in base.parameters()),initial_training_history=first,before=before,branches={},scope='Same frozen tests for both branches; train/validation/test disjoint examples, shared vocabulary/templates. Replay has extra old training examples; not a matched-compute proof or general continual-learning benchmark. Test never selects checkpoint.')
 outdir.mkdir(parents=True,exist_ok=True);torch.save(dict(state_dict=base.state_dict(),vocab=vocab,hidden=hidden),outdir/'before.pt')
 for replay in [False,True]:
  model=copy.deepcopy(base);training=groups['quantity']['train']+(groups['legacy']['train'] if replay else []);validation=groups['quantity']['validation']+(groups['legacy']['validation'] if replay else []);history=phase(model,training,validation,vocab);results={task:evaluate(model,g['test'],vocab) for task,g in groups.items()};name='replay' if replay else 'new_only';report['branches'][name]=dict(history=history,training_examples=len(training),**results);torch.save(dict(state_dict=model.state_dict(),vocab=vocab,hidden=hidden),outdir/f'{name}.pt');print(json.dumps(dict(seed=seed,stage=name,**{task:{k:v[k] for k in ['total','meaning_preserved','exact']} for task,v in results.items()})),flush=True)
 (outdir/'dataset.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8');(outdir/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--seed',type=int,default=17);p.add_argument('--hidden',type=int,default=80);p.add_argument('--out',type=Path,default=ROOT/'rehearsal_experiment/seed17');a=p.parse_args();run(a.seed,a.out,a.hidden)
