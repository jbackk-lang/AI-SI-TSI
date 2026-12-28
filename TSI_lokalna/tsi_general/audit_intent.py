"""Own trained detector of requests to check the previous response."""
from pathlib import Path
import json,hashlib,torch
from torch import nn
from conversation_encoder import IntentModel,features as base_features,words
def features(text):
    return base_features(" ".join(t for t in words(text) if any(c.isalnum() for c in t)))
class AuditModel(IntentModel):
    def __init__(self,embedding_dim=32,hidden_dim=32):
        super().__init__();self.embedding=nn.Embedding(4096,embedding_dim,padding_idx=0);self.encoder=nn.GRU(embedding_dim,hidden_dim,batch_first=True,bidirectional=True);self.head=nn.Sequential(nn.Linear(2*hidden_dim,hidden_dim),nn.Tanh(),nn.Linear(hidden_dim,2))
class AuditIntent:
    def __init__(self,root):self.root=Path(root);self.model=None
    @torch.inference_mode()
    def predict(self,text):
        if len(words(text))>48 or ':' in text:return None
        folder=self.root/'artifacts/audit_intent'
        if not (folder/'active.json').exists():return None
        if self.model is None:
            self.meta=json.loads((folder/'active.json').read_text());p=folder/'model.pt'
            if not self.meta.get('enabled'):return None
            if self.meta.get('features')!='subword_alphanumeric_v1':raise ValueError('Audit feature schema mismatch')
            if hashlib.sha256(p.read_bytes()).hexdigest()!=self.meta['sha256']:raise ValueError('Audit intent checksum mismatch')
            self.model=AuditModel(**self.meta.get("architecture",{}));self.model.load_state_dict(torch.load(p,weights_only=True,map_location='cpu')['weights']);self.model.eval()
        confidence=float(self.model(features(text).unsqueeze(0)).softmax(-1)[0,1])
        if confidence<self.meta.get('clarify_threshold',self.meta['threshold']):return None
        return {'intent':'self_audit' if confidence>=self.meta['threshold'] else 'self_audit_candidate','confidence':confidence,'model_id':self.meta['model_id']}
