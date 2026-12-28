"""Learned conversational intent selection; no per-command regular expressions."""
import hashlib,json,re,unicodedata
from pathlib import Path
import torch
from torch import nn

LABELS=['knowledge','internet','clock','writing_advice','symbolic','arithmetic','other']
def words(text):
    text=''.join(c for c in unicodedata.normalize('NFKD',text.lower().replace('ł','l')) if not unicodedata.combining(c))
    return re.findall(r'\w+|[^\w\s]',text)
def features(text):
    tokens=words(text)[:48];out=torch.zeros(48,24,dtype=torch.long)
    for j,word in enumerate(tokens):
        w='^'+word+'$';parts=list(dict.fromkeys(w[i:i+n] for n in (2,3,4) for i in range(len(w)-n+1)))[:24]
        for k,part in enumerate(parts):out[j,k]=1+int.from_bytes(hashlib.blake2b(part.encode(),digest_size=4).digest(),'little')%4095
    return out
class IntentModel(nn.Module):
    def __init__(self):
        super().__init__();self.embedding=nn.Embedding(4096,48,padding_idx=0);self.encoder=nn.GRU(48,64,batch_first=True,bidirectional=True);self.head=nn.Sequential(nn.Linear(128,64),nn.Tanh(),nn.Linear(64,len(LABELS)))
    def forward(self,x):
        mask=(x!=0).unsqueeze(-1);v=(self.embedding(x)*mask).sum(2)/mask.sum(2).clamp_min(1)
        lengths=(x!=0).any(-1).sum(1).clamp_min(1)
        packed=nn.utils.rnn.pack_padded_sequence(v,lengths.cpu(),batch_first=True,enforce_sorted=False)
        packed_h,end=self.encoder(packed)
        h,_=nn.utils.rnn.pad_packed_sequence(packed_h,batch_first=True,total_length=48)
        valid=(x!=0).any(-1).unsqueeze(-1);mean=(h*valid).sum(1)/valid.sum(1).clamp_min(1)
        endpoint=torch.cat((end[-2],end[-1]),-1)
        return self.head(.5*mean+.5*endpoint)
class IntentReader:
    def __init__(self,root):self.root=Path(root);self.model=None
    @torch.inference_mode()
    def predict(self,text):
        if len(words(text))>48:return {'intent':'other','confidence':0,'accepted':False,'reason':'length'}
        if self.model is None:
            meta=json.loads((self.root/'artifacts/conversation/active.json').read_text(encoding='utf-8'));path=self.root/meta['checkpoint']
            if hashlib.sha256(path.read_bytes()).hexdigest()!=meta['sha256']:raise ValueError('Conversation model checksum mismatch')
            cp=torch.load(path,map_location='cpu',weights_only=True);self.model=IntentModel();self.model.load_state_dict(cp['weights']);self.model.eval();self.meta=meta
        p=self.model(features(text).unsqueeze(0)).softmax(-1)[0];i=int(p.argmax());confidence=float(p[i])
        return {'intent':LABELS[i],'confidence':confidence,'accepted':LABELS[i]!='other' and confidence>=self.meta['threshold'],'model_id':self.meta['model_id'],'method':'trained_subword_gru_intent'}
