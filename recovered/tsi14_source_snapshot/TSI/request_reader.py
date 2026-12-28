"""Trained request and requested-role heads, independently versioned from dialogue memory."""
from pathlib import Path
import json,hashlib
import torch
from torch import nn
from conversation_encoder import IntentModel,features,words
GOALS=['capabilities','document_help','source_question','other']
ROLES=['time','location','actor','recipient','object','unspecified']
class RequestModel(IntentModel):
    def __init__(self):
        super().__init__();self.embedding=nn.Embedding(4096,96,padding_idx=0);self.encoder=nn.GRU(96,128,batch_first=True,bidirectional=True);self.head=nn.Sequential(nn.Linear(256,192),nn.Tanh(),nn.Linear(192,10));self.role_head=nn.Sequential(nn.Linear(256,512),nn.GELU(),nn.Dropout(.05),nn.Linear(512,6))
    def forward(self,x):
        vectors=[]
        hook=self.head.register_forward_pre_hook(lambda module,args:vectors.append(args[0]))
        try:z=super().forward(x)
        finally:hook.remove()
        return torch.cat((z[:,:4],self.role_head(vectors[0])),dim=-1)
class RequestReader:
    def __init__(self,root):self.root=Path(root);self.model=None
    @torch.inference_mode()
    def predict(self,text):
        if len(words(text))>48:return None
        if self.model is None:
            torch.set_num_threads(1);folder=self.root/'artifacts/requests_protected';self.meta=json.loads((folder/'active.json').read_text());p=folder/'model.pt'
            if hashlib.sha256(p.read_bytes()).hexdigest()!=self.meta['sha256']:raise ValueError('Request weights checksum mismatch')
            self.model=RequestModel();self.model.load_state_dict(torch.load(p,weights_only=True,map_location='cpu')['weights']);self.model.eval()
        z=self.model(features(text).unsqueeze(0))[0];p=z[:4].softmax(-1);r=z[4:].softmax(-1);goal=GOALS[int(p.argmax())]
        if goal=='other' or float(p.max())<max(self.meta['threshold'],.98 if goal=='document_help' else 0):return None
        guard_confidence=None
        if goal=='capabilities':
            if not hasattr(self,'guard'):
                folder=self.root/'artifacts/dialogue_policy';manifest=json.loads((folder/'active.json').read_text());checkpoint=folder/'encoder.pt'
                if hashlib.sha256(checkpoint.read_bytes()).hexdigest()!=manifest['sha256']['encoder.pt']:raise ValueError('Capability guard checksum mismatch')
                self.guard=IntentModel();self.guard.load_state_dict(torch.load(checkpoint,weights_only=True,map_location='cpu')['weights']);self.guard.eval()
            broad=self.guard(features(text).unsqueeze(0))[0].softmax(-1);guard_confidence=float(broad[0])
            if int(broad.argmax())!=0 or guard_confidence<.97:return None
        candidate=ROLES[int(r.argmax())] if goal=='source_question' else 'unspecified'
        from case_frame_parser import QUESTION_ROLES
        token=words(text)[:1];confirmed=bool(float(r.max())>=.90 and goal=='source_question' and token and QUESTION_ROLES.get(token[0])==candidate and candidate in ('time','location','recipient','object'))
        return {'intent':goal,'confidence':float(p.max()),'requested_role':candidate if confirmed else 'unspecified','candidate_role':candidate,'role_confirmed':confirmed,'role_confidence':float(r.max()) if goal=='source_question' else None,'capability_guard_confidence':guard_confidence,'method':'trained_request_role_gru','model_id':self.meta['model_id']}

def route(app,text,data,session,allowed_goals=None):
    if not hasattr(app,'_request_reader'):app._request_reader=RequestReader(app.root)
    decision=data['_understanding']['decision'] if '_understanding' in data else app._request_reader.predict(text)
    if decision is None or (allowed_goals is not None and decision['intent'] not in allowed_goals):return None
    en=data.get('response_language')=='en';goal=decision['intent'];result={'status':'conversation_result','learned_request':decision,'answer_language':'en' if en else 'pl'}
    if goal=='capabilities':
        result['answer']='I can work with supplied text and documents, retrieve notes, calculate using tools and read selected online sources. Add a document or describe your task.' if en else 'Mogę opracowywać podany tekst i dokumenty, odnajdywać notatki, korzystać z narzędzi obliczeniowych i czytać wybrane źródła internetowe. Dodaj dokument albo opisz zadanie.'
    elif goal=='document_help':
        result['answer']='Expand Documents and source text. Select TXT, DOC, DOCX, PDF, MD or CSV, or paste the document text. Then ask a question. DOC requires Microsoft Word. Equation transcriptions need review.' if en else 'Rozwiń „Dokumenty i tekst źródłowy”. Wybierz TXT, DOC, DOCX, PDF, MD lub CSV albo wklej treść dokumentu. Następnie zadaj pytanie. DOC wymaga Microsoft Worda. Odczytane wzory trzeba sprawdzić z oryginałem.'
    elif goal=='source_question':
        from document_material import active_sources,answer
        sources=active_sources(app,session,allow_documents=data.get('use_material') is not False)
        if sources:
            result=answer(app,text,session,sources=sources,response_language=data.get('response_language','pl'));result['learned_request']=decision;return result
        role=decision['requested_role'] if decision['role_confidence']>=.90 else 'unspecified'
        labels={'time':'terminie','location':'miejscu','actor':'osobie wykonującej czynność','recipient':'odbiorcy','object':'obiekcie','unspecified':'treści źródłowej'}
        result.update(status='needs_clarification',answer='I need the relevant source text or document to answer this question. Add it in Documents and source text, then repeat the question.' if en else 'Brakuje informacji o '+labels[role]+'. Dodaj dokument lub wklej odpowiedni tekst w „Dokumenty i tekst źródłowy”, a następnie ponów pytanie.',request_matrix={'requested_role':role,'missing':['source_text'],'evidence_state':'missing'})
    return result
