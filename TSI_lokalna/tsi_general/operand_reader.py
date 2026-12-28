"""Learned operation/argument reader with subword representations, version 2."""
from pathlib import Path
import json,hashlib,re
import torch
from torch import nn
from operand_base import Model as LegacyModel,OPS,tokenize,tensorize

def pieces(word):
    if word=='<num>' or not word.isalpha():return []
    value='^'+word+'$'
    return list(dict.fromkeys(value[i:i+n] for n in (2,3,4) for i in range(len(value)-n+1)))[:24]

def hashes(word):return [1+int.from_bytes(hashlib.blake2b(v.encode(),digest_size=4).digest(),'little')%2047 for v in pieces(word)]

def batch(rows,vocab):
    x,p=tensorize(rows,vocab);g=torch.zeros(len(rows),64,24,dtype=torch.long)
    for i,row in enumerate(rows):
        for j,word in enumerate(tokenize(row['text'])[0]):
            indices=hashes(word)
            if indices:g[i,j,:len(indices)]=torch.tensor(indices)
    return x,p,g

class SubwordModel(LegacyModel):
    def __init__(self,vocabulary,width=96):
        super().__init__(vocabulary,width);self.subwords=nn.Embedding(2048,64,padding_idx=0)
    def forward(self,x,positions,grams):
        mask=(grams!=0).unsqueeze(-1)
        sub=(self.subwords(grams)*mask).sum(2)/mask.sum(2).clamp_min(1)
        word=self.embedding(x);unknown=(x==1).unsqueeze(-1)
        embedding=torch.where(unknown,sub,.75*word+.25*sub)
        h,_=self.encoder(embedding);valid=(x!=0).unsqueeze(-1)
        pooled=(h*valid).sum(1)/valid.sum(1).clamp_min(1)
        selected=h.gather(1,positions.clamp_min(0).unsqueeze(-1).expand(-1,-1,h.shape[-1]))
        return self.operation(pooled),self.pointers(selected).transpose(1,2).masked_fill((positions<0).unsqueeze(1),-1e9)

class OperandReader:
    def __init__(self,root):self.root=Path(root);self.loaded=False
    def load(self):
        if self.loaded:return
        self.meta=json.loads((self.root/'artifacts/operand_reader/active.json').read_text(encoding='utf-8'))
        path=self.root/self.meta['checkpoint']
        if hashlib.sha256(path.read_bytes()).hexdigest()!=self.meta['sha256']:raise ValueError('Operand checkpoint checksum mismatch')
        cp=torch.load(path,map_location='cpu',weights_only=True);self.vocab=cp['vocab'];self.version=cp.get('version',1)
        self.model=SubwordModel(len(self.vocab),cp['width']) if self.version==2 else LegacyModel(len(self.vocab),cp['width'])
        self.model.load_state_dict(cp['weights']);self.model.eval();self.lexical_pieces=set(cp.get('lexical_pieces',[]));self.loaded=True
    @torch.inference_mode()
    def read(self,text):
        tokens,values,positions=tokenize(text)
        if len(values)!=2 or len(tokens)>64:return None
        self.load()
        unknown=[t for t in tokens if t not in self.vocab]
        if self.version==1 and unknown:return None
        if any(not pieces(t) or len(set(pieces(t))&self.lexical_pieces)/len(pieces(t))<.65 for t in unknown):return None
        if set(tokens)&{'nie','not','if','jesli','lub','albo','or','unless','kg','cm','m','zl',';'}:return None
        x,p,g=batch([{'text':text}],self.vocab)
        op,ptr=self.model(x,p,g) if self.version==2 else self.model(x,p)
        probs=op.softmax(-1)[0];kind=int(probs.argmax());q=ptr.softmax(-1)[0];indices=q.argmax(-1).tolist()
        confidence=min(float(probs.max()),*[float(q[j,k]) for j,k in enumerate(indices)])
        if kind==4 or confidence<self.meta.get('threshold',.97) or len(set(indices))!=2:return None
        a,b=[values[k] for k in indices];operator=OPS[kind]
        if operator=='divide' and float(b)==0:return None
        if any(abs(float(v))>1e6 for v in (a,b)):return None
        return {'operator':operator,'values':[a,b],'number_indices':indices,'expression':'('+a+')'+{'add':'+','subtract':'-','multiply':'*','divide':'/'}[operator]+'('+b+')','confidence':confidence,'model_id':self.meta['model_id'],'method':'trained_sequence_operation_and_argument_pointers','representation':'subword_v2' if self.version==2 else 'word_v1','unseen_words':unknown,'input_tokens':tokens,'scope':'bounded learned binary arithmetic; not arbitrary-language understanding'}
