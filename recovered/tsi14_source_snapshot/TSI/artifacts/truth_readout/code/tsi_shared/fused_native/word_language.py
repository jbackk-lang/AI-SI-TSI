import re,torch
from torch import nn
from .network import VOCAB
from .language import LANGUAGE_OPERATORS
TOKEN=re.compile(r'\w+(?:-\w+)*|[^\w\s]',re.UNICODE)
def tokenize(text):
 if not text or len(text)>160:raise ValueError('Instruction outside length contract')
 return [(m.group(),m.start(),m.end()) for m in TOKEN.finditer(text)]
class WordInstructionBridge(nn.Module):
 def __init__(self,frozen_memory):
  super().__init__();self.memory=frozen_memory
  for p in self.memory.parameters():p.requires_grad_(False)
  self.context=nn.GRU(96,64,batch_first=True,bidirectional=True);self.operator=nn.Linear(128,7);self.arguments=nn.Linear(128,2);self.cache={}
 def train(self,mode=True):
  super().train(mode);self.memory.eval();return self
 def trainable_state(self):return {k:v for k,v in self.state_dict().items() if not k.startswith('memory.')}
 def load_trainable_state(self,state):
  result=self.load_state_dict(state,strict=False)
  if result.unexpected_keys or any(not k.startswith('memory.') for k in result.missing_keys):raise ValueError('Invalid word bridge checkpoint')
 def vectors(self,words):
  # Cache contains frozen neural encoder vectors, never answers or labels.
  missing=list(dict.fromkeys(w for w in words if w not in self.cache))
  if missing:
   if any(len(w)>32 for w in missing):raise ValueError('Word outside encoder contract')
   tokens=torch.zeros(len(missing),max(map(len,missing)),dtype=torch.long)
   for i,w in enumerate(missing):tokens[i,:len(w)]=torch.tensor([VOCAB[c] for c in w])
   with torch.no_grad():encoded=self.memory.names(tokens)
   self.cache.update({w:v.detach() for w,v in zip(missing,encoded)})
  return torch.stack([self.cache[w] for w in words])
 def forward(self,texts):
  tokens=[tokenize(text) for text in texts];lengths=torch.tensor([len(t) for t in tokens]);width=int(lengths.max());features=torch.zeros(len(texts),width,96);allowed=torch.zeros(len(texts),width,dtype=torch.bool)
  all_words=[w for sentence in tokens for w,start,end in sentence];encoded=self.vectors(all_words);offset=0
  for i,sentence in enumerate(tokens):
   features[i,:len(sentence)]=encoded[offset:offset+len(sentence)];offset+=len(sentence)
   allowed[i,:len(sentence)]=torch.tensor([bool(re.fullmatch(r'\w+(?:-\w+)*',w)) and len(w)<=16 for w,start,end in sentence])
  packed=nn.utils.rnn.pack_padded_sequence(features,lengths,batch_first=True,enforce_sorted=False);context,h=self.context(packed);context,_=nn.utils.rnn.pad_packed_sequence(context,batch_first=True,total_length=width)
  return self.operator(torch.cat([h[-2],h[-1]],-1)),self.arguments(context).transpose(1,2).masked_fill(~allowed.unsqueeze(1),-1e4),tokens
 def interpret_batch(self,texts):
  with torch.no_grad():o,p,tokens=self(texts)
  results=[]
  for j in range(len(texts)):
   op=LANGUAGE_OPERATORS[int(o[j].argmax())];count=1 if op in ['READ','NOT'] else 2;indices=p[j].argmax(-1).tolist()[:count]
   results.append(dict(operator=op,arguments=[tokens[j][i][0] for i in indices],scope='learned word-level single instruction'))
  return results
 def interpret(self,text):return self.interpret_batch([text])[0]
