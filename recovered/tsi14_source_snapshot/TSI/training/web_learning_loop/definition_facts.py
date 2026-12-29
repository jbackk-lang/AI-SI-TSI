"""Question-role neural matrix and source-bound definition relations."""
from pathlib import Path
import re,json,hashlib,torch
from torch import nn
ROLES=['property','participants','purpose','composition','condition','other']
PATTERNS={
 'property':r'\b(?:mając\w*|posiadając\w*)\s+([^,;.]+)',
 'participants':r'\b(?:pomiędzy|między)\s+([^,;.]+)',
 'purpose':r'\b(?:służ\w*\s+do|przeznaczon\w*\s+do|używan\w*\s+do|wykorzystywan\w*\s+do|urządzen\w*\s+do|przyrząd\w*\s+do|narzędzi\w*\s+do)\s+([^;.]+)',
 'composition':r'\b(?:składając\w*\s+się\s+z|złożon\w*\s+z)\s+([^;.]+)',
 'condition':r'\b(?:jeśli|jeżeli|gdy|pod warunkiem że)\s+([^;.]+)'}

def relations(gloss):
    return {role:[{'text':m[1].strip(),'start':m.start(1),'end':m.end(1)} for m in re.finditer(pattern,gloss,re.I)] for role,pattern in PATTERNS.items()}

class FactQuestionReader:
    def __init__(self,root):self.root=Path(root);self.model=None
    @torch.inference_mode()
    def predict(self,text):
        from conversation_encoder import IntentModel,features
        if self.model is None:
            folder=self.root/'artifacts/definition_questions';meta=json.loads((folder/'active.json').read_text());path=folder/'model.pt'
            if hashlib.sha256(path.read_bytes()).hexdigest()!=meta['sha256']:raise ValueError('Definition reader checksum mismatch')
            self.model=IntentModel();self.model.head[-1]=nn.Linear(64,len(ROLES));self.model.load_state_dict(torch.load(path,weights_only=True,map_location='cpu')['weights']);self.model.eval()
        p=self.model(features(re.sub(r'[?!,.;]',' ',text).strip()).unsqueeze(0)).softmax(-1)[0];i=int(p.argmax())
        return {'role':ROLES[i],'confidence':float(p[i])}

def route(app,mode,text,data,session):
    if mode!='auto':return None
    state=app.dialogue.state(session) or {};word=state.get('dictionary_query')
    if not word:return None
    if not hasattr(app,'_fact_question_reader'):app._fact_question_reader=FactQuestionReader(app.root)
    decision=app._fact_question_reader.predict(text)
    if decision['role']=='other' or decision['confidence']<.90:return None
    from offline_dictionary import OfflineDictionary
    entries=OfflineDictionary(app.root).lookup(word);candidates=[]
    for e in entries:
        for sense in e['senses']:
            for gloss in sense['glosses']:
                for span in relations(gloss).get(decision['role'],[]):
                    candidates.append({'answer':span['text'],'definition':gloss,'span':span,'word':e['word'],'source':e['source']})
    unique={r['answer'].casefold():r for r in candidates};en=data.get('response_language')=='en';language='en' if en else 'pl'
    if len(unique)!=1:
        return {'status':'needs_clarification','answer':('The definition does not identify one answer to this question. Specify the meaning or provide more context.' if en else 'Definicja nie wskazuje jednej odpowiedzi na to pytanie. Doprecyzuj znaczenie słowa albo podaj szerszy kontekst.'),'answer_language':language,'definition_question':decision,'candidates':list(unique.values())}
    chosen=next(iter(unique.values()))
    return {'status':'definition_fact','answer':chosen['answer'],'answer_language':language,'definition_question':decision,'evidence':[chosen],'evidence_scope':'explicit_relation_in_active_dictionary_definition','sources':[{'title':chosen['word'],'url':chosen['source'],'offline':True}]}
