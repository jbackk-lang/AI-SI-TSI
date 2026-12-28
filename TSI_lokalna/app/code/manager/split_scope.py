"""Separate neural action/polarity heads; controlled known-vocabulary syntax test."""
import local_scope as experiment
from local_scope import *

class SplitScope(LocalScope):
 def __init__(self,teacher):
  super().__init__(teacher)
  self.tags=nn.Linear(128,3)
  self.polarity=nn.Linear(128,2)
 def details(self,x,lengths):
  packed=nn.utils.rnn.pack_padded_sequence(x,lengths,batch_first=True,enforce_sorted=False)
  packed,_=self.local(packed)
  seq,_=nn.utils.rnn.pad_packed_sequence(packed,batch_first=True,total_length=x.shape[1])
  action=self.tags(seq).log_softmax(-1);polarity=self.polarity(seq).log_softmax(-1)
  # Five joint classes retain the same training annotations and evaluator.
  token=torch.stack([action[:,:,0],action[:,:,1]+polarity[:,:,0],action[:,:,1]+polarity[:,:,1],action[:,:,2]+polarity[:,:,0],action[:,:,2]+polarity[:,:,1]],-1)
  valid=torch.arange(x.shape[1])[None,:]<lengths[:,None]
  pool=token.masked_fill(~valid[:,:,None],-1e4).logsumexp(1)-lengths.float().log()[:,None]
  mean=(seq*valid[:,:,None]).sum(1)/lengths[:,None]
  with torch.no_grad():old=self.teacher(x,lengths)
  return old+self.correction(torch.cat([pool,mean],-1)),token,old

original_data=experiment.make_data
def new_data():
 d=original_data();rows=[]
 # Known words, unseen punctuation/placement families in this experiment.
 for fi,(positive,negative) in enumerate([('chcę ( {x} )','nie chcę ( {x} )'),('proszę , {x} , pokaż','proszę , {x} , pomiń')]):
  for s in ['rozwiązania równania','pierwiastki równania','miejsca zerowe funkcji','wartości x']:
   for p in ['wykres funkcji','rysunek funkcji','grafikę funkcji','krzywą funkcji']:
    for y in range(3):
     chunks=[]
     for phrase,axis,on in [(s,0,y!=2),(p,1,y!=0)]:
      template=positive if on else negative;before,after=template.split('{x}')
      count=lambda t:len(re.findall(r'\w+|[^\w\s]',t.lower()))
      chunks.append((template.format(x=phrase),[0]*count(before)+[1+2*axis+int(not on)]*count(phrase)+[0]*count(after)))
     for reverse in (False,True):
      a,b=chunks[::-1] if reverse else chunks
      rows.append(dict(text=a[0]+' ; '+b[0],label=y,tags=a[1]+[0]+b[1],family=f'fresh_known_words_{fi}'))
 assert not {r['text'] for r in rows}&{r['text'] for r in d['train']+d['dev']}
 d['final']=rows;return d

if __name__=='__main__':
 experiment.LocalScope=SplitScope
 experiment.make_data=new_data
 experiment.RUN=HERE/'split_scope_artifacts';experiment.DEST=OUT/'split_scope'
 experiment.main()
