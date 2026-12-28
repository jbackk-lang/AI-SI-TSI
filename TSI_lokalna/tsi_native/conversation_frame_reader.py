"""Learned dialogue act and numeric role reader. No command-phrase dispatch."""
import hashlib,re,unicodedata
import torch
from torch import nn
GOALS=('greeting','chat','writing','state_set','state_change','state_shift',
       'ask_now','ask_before','recall','relation','no_change','reset','web','tool','other')
TAGS=('O','SET','OLD','NEW','DELTA')
LIMIT=96

def tokens(text):
    text=''.join(c for c in unicodedata.normalize('NFKD',text.lower().replace('ł','l')) if not unicodedata.combining(c))
    return re.findall(r'\d+|[^\W\d_]+|[^\w\s]',text,re.UNICODE)

def features(text):
    words=tokens(text)
    if len(words)>LIMIT:raise ValueError('Reader context overflow')
    result=torch.zeros(LIMIT,16,dtype=torch.long)
    for i,token in enumerate(words):
        word='^'+('<num>' if token.isdigit() else token)+'$'
        pieces=list(dict.fromkeys(word[j:j+n] for n in (2,3,4) for j in range(len(word)-n+1)))[:16]
        for j,part in enumerate(pieces):result[i,j]=1+int.from_bytes(hashlib.blake2b(part.encode(),digest_size=4).digest(),'little')%4095
    return result

class FrameModel(nn.Module):
    def __init__(self):
        super().__init__();self.embedding=nn.Embedding(4096,32,padding_idx=0)
        self.encoder=nn.GRU(32,48,batch_first=True,bidirectional=True)
        self.goal=nn.Linear(96,len(GOALS));self.roles=nn.Linear(96,len(TAGS))
    def forward(self,x):
        valid=x.ne(0).any(-1);mask=x.ne(0).unsqueeze(-1)
        embeddings=(self.embedding(x)*mask).sum(2)/mask.sum(2).clamp_min(1)
        packed=nn.utils.rnn.pack_padded_sequence(embeddings,valid.sum(1).clamp_min(1).cpu(),batch_first=True,enforce_sorted=False)
        encoded,last=self.encoder(packed)
        h,_=nn.utils.rnn.pad_packed_sequence(encoded,batch_first=True,total_length=LIMIT)
        end=torch.cat((last[-2],last[-1]),-1)
        return self.goal(end),self.roles(h)

class ConversationFrameReader:
    def __init__(self,checkpoint):
        cp=torch.load(checkpoint,weights_only=True,map_location='cpu')
        if cp.get('schema')!='tsi.dialogue.reader/1':raise ValueError('Invalid reader checkpoint')
        self.model=FrameModel();self.model.load_state_dict(cp['weights']);self.model.eval().requires_grad_(False)
    @torch.inference_mode()
    def read(self,text):
        words=tokens(text)
        if not words or len(words)>LIMIT:return dict(goal='other',accepted=False,reason='length',bindings={})
        goal,roles=self.model(features(text).unsqueeze(0))
        g=goal[0].softmax(-1);p=roles[0,:len(words)].softmax(-1)
        name=GOALS[int(g.argmax())];bindings={};unassigned=[]
        for i,word in enumerate(words):
            if not word.isdigit():continue
            role=TAGS[int(p[i].argmax())]
            if role=='O' or float(p[i].max())<.80:unassigned.append(i);continue
            value=int(word)
            if i and words[i-1]=='-':value=-value
            bindings.setdefault(role,[]).append(value)
        accepted=float(g.max())>=.85
        if name in ('state_set','state_change','state_shift') and unassigned:accepted=False
        return dict(goal=name,confidence=float(g.max()),accepted=accepted,bindings=bindings,
                    unassigned_numbers=unassigned,method='learned_dialogue_act_and_token_roles')
