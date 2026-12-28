"""Trained KHIPU dialogue policy; exact speaker channels, no phrase-to-act rules."""
from pathlib import Path
import json,hashlib
import torch
from torch import nn
from conversation_encoder import IntentModel,features,words
from tsi_khipu import StateBottleneck

class DialogueModel(nn.Module):
    def __init__(self,axes=None,quantized=False,width=64):
        super().__init__();self.code=nn.Identity() if axes is None else StateBottleneck(128,axes,quantized);self.rnn=nn.GRU((128 if axes is None else axes)+4,width,batch_first=True);self.head=nn.Linear(width,8)
    def forward(self,x,roles,lengths):
        z=torch.cat((self.code(x),roles),-1);packed=nn.utils.rnn.pack_padded_sequence(z,lengths.cpu(),batch_first=True,enforce_sorted=False);_,h=self.rnn(packed);return self.head(h[-1])
class DialoguePolicy:
    def __init__(self,root):self.root=Path(root);self.loaded=False
    def load(self):
        if self.loaded:return
        torch.set_num_threads(1)
        folder=self.root/'artifacts/dialogue_policy';self.meta=json.loads((folder/'active.json').read_text(encoding='utf-8'))
        for filename,sha in self.meta['sha256'].items():
            if hashlib.sha256((folder/filename).read_bytes()).hexdigest()!=sha:raise ValueError('Dialogue weights checksum mismatch')
        self.encoder=IntentModel();self.encoder.load_state_dict(torch.load(folder/'encoder.pt',weights_only=True,map_location='cpu')['weights']);self.encoder.eval();self.models=[]
        for filename in self.meta['models']:
            cp=torch.load(folder/filename,weights_only=True,map_location='cpu');m=DialogueModel(cp['axes'],cp['quantized'],cp['weights']['head.weight'].shape[1]);m.load_state_dict(cp['weights']);m.eval();self.models.append((m,cp['mean'],cp['scale']))
        self.loaded=True
    @torch.inference_mode()
    def predict(self,turns):
        if not turns or len(turns)>4 or any(len(words(t['text']))>48 for t in turns):return None
        self.load();hidden=[]
        def capture(module,args):hidden.append(args[0])
        handle=self.encoder.head.register_forward_pre_hook(capture)
        try:source_prob=self.encoder(torch.stack([features(t['text']) for t in turns])).softmax(-1)
        finally:handle.remove()
        vector=torch.cat(hidden);roles=torch.zeros(1,4,4);length=torch.tensor([len(turns)])
        for j,t in enumerate(turns):roles[0,j,['user','assistant','source'].index(t['role'])]=1;roles[0,j,3]=(j+1)/4
        probabilities=[]
        for model,mean,scale in self.models:
            x=torch.zeros(1,4,128);x[0,:len(turns)]=(vector-mean)/scale;probabilities.append(model(x,roles,length).softmax(-1)[0])
        p=torch.stack(probabilities);self.last_probabilities=p.tolist();chosen=p.argmax(-1)
        if len(set(chosen.tolist()))!=1:return None
        index=int(chosen[0]);confidence=float(p[:,index].min())
        if confidence<self.meta['threshold'] or self.meta['labels'][index]=='other':return None
        if index!=7:
            last=int(source_prob[-1].argmax())
            if last!=6 and last!=index:return None
            users=[i for i,t in enumerate(turns) if t['role']=='user']
            if not any(int(source_prob[i].argmax())==index and float(source_prob[i,index])>=.90 for i in users):return None
        return {'intent':self.meta['labels'][index],'confidence':confidence,'model_id':self.meta['model_id'],'variant':self.meta['variant'],'method':'trained_khipu_dialogue_consensus','turns_used':len(turns)}
