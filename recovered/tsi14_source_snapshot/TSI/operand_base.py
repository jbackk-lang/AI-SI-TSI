"""Learned binary operation and argument pointers. No complete-command regex grammar."""
from pathlib import Path
import re,json,hashlib,sys
import torch
from torch import nn
OPS=['add','subtract','multiply','divide','reject']

def tokenize(text):
    from number_words import normalize
    # Separate the operator word before cardinal normalization; otherwise
    # a binary "trzy minus siedem" looks like an invalid single cardinal group.
    text=' minus '.join(normalize(part) for part in re.split(r'\bminus\b',text,flags=re.I))
    def sign(m):
        before=text[:m.start()].rstrip()
        if before and before[-1].isdigit():return 'minus '+m[1]
        return m[1][1:] if m[1].startswith('-') else '-'+m[1]
    text=re.sub(r'\bminus\s+(-?\d+(?:[.,]\d+)?)',sign,text)
    tokens=[];values=[];positions=[]
    for m in re.finditer(r'-?\d+(?:[.,]\d+)?|[a-z]+|[^\w\s]',text):
        word=m[0]
        if re.fullmatch(r'-?\d+(?:[.,]\d+)?',word):
            if word.startswith('-') and tokens and tokens[-1]=='<num>':tokens.append('-');word=word[1:]
            positions.append(len(tokens));values.append(word.replace(',','.'));tokens.append('<num>')
        elif word not in ('.','?','!',','):tokens.append(word)
    return tokens,values,positions

class Model(nn.Module):
    def __init__(self,vocabulary,width=96):
        super().__init__();self.embedding=nn.Embedding(vocabulary,64,padding_idx=0)
        self.encoder=nn.GRU(64,width,batch_first=True,bidirectional=True)
        self.operation=nn.Linear(width*2,5);self.pointers=nn.Linear(width*2,2)
    def forward(self,x,positions):
        h,_=self.encoder(self.embedding(x));mask=(x!=0).unsqueeze(-1)
        pooled=(h*mask).sum(1)/mask.sum(1).clamp_min(1)
        selected=h.gather(1,positions.clamp_min(0).unsqueeze(-1).expand(-1,-1,h.shape[-1]))
        pointer=self.pointers(selected).transpose(1,2).masked_fill((positions<0).unsqueeze(1),-1e9)
        return self.operation(pooled),pointer

def tensorize(rows,vocab):
    x=torch.zeros(len(rows),64,dtype=torch.long);p=torch.full((len(rows),4),-1,dtype=torch.long)
    for i,row in enumerate(rows):
        tokens,_,positions=tokenize(row['text'])
        if len(tokens)>64 or len(positions)>4:raise ValueError('Input exceeds learned reader bounds')
        x[i,:len(tokens)]=torch.tensor([vocab.get(t,1) for t in tokens])
        if positions:p[i,:len(positions)]=torch.tensor(positions)
    return x,p

class OperandReader:
    def __init__(self,root):self.root=Path(root);self.loaded=False
    def load(self):
        if self.loaded:return
        meta=json.loads((self.root/'artifacts/operand_reader/active.json').read_text(encoding='utf-8'))
        path=self.root/meta['checkpoint'];assert hashlib.sha256(path.read_bytes()).hexdigest()==meta['sha256']
        cp=torch.load(path,map_location='cpu',weights_only=True)
        self.vocab=cp['vocab'];self.model=Model(len(self.vocab),cp['width']);self.model.load_state_dict(cp['weights']);self.model.eval();self.meta=meta;self.loaded=True
    @torch.inference_mode()
    def read(self,text):
        tokens,values,positions=tokenize(text)
        if len(values)!=2 or len(tokens)>64:return None
        self.load()
        if any(t not in self.vocab for t in tokens):return None
        # Boundaries that must not be inferred away by a confidence score.
        if set(tokens)&{'nie','not','if','jesli','lub','albo','or','unless','kg','cm','m','zl',';'}:return None
        x,p=tensorize([{'text':text}],self.vocab);op,ptr=self.model(x,p)
        probability=op.softmax(-1)[0];kind=int(probability.argmax());q=ptr.softmax(-1)[0];indices=q.argmax(-1).tolist()
        confidence=min(float(probability.max()),*[float(q[j,k]) for j,k in enumerate(indices)])
        if kind==4 or confidence<self.meta.get('threshold',.97) or len(set(indices))!=2:return None
        a,b=[values[k] for k in indices];operator=OPS[kind];symbol={'add':'+','subtract':'-','multiply':'*','divide':'/'}[operator]
        if operator=='divide' and float(b)==0:return None
        if any(abs(float(v))>1e6 for v in (a,b)):return None
        return {'operator':operator,'values':[a,b],'number_indices':indices,'expression':'('+a+')'+symbol+'('+b+')','confidence':confidence,'model_id':self.meta['model_id'],'method':'trained_sequence_operation_and_argument_pointers','input_tokens':tokens,'scope':'bounded binary arithmetic; confidence is not proof of arbitrary language interpretation'}
