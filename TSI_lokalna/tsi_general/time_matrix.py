"""Learned requested-field and temporal-reference matrix; system-clock executor."""
from pathlib import Path
import json,hashlib
import torch
from torch import nn
from conversation_encoder import IntentModel,features,words
FIELDS=['hour','date','weekday','datetime','unsupported','other']
# Lexical concepts constrain the output schema, not whole command phrases.
CONCEPTS={'hour':{'godzina','godzine','godziny','godziny','czas','time','clock'},'date':{'data','date','daty','calendar','kalendarzowa'},'weekday':{'dzien','dnia','dni','day','weekday','tygodnia','dzisiejszego'}}
def field_constraint(text):
    tokens=set(words(text));concepts={field for field,lexemes in CONCEPTS.items() if tokens&lexemes}
    if 'date' in concepts:return 'datetime' if 'hour' in concepts else 'date'
    if 'weekday' in concepts:return 'weekday'
    if 'hour' in concepts:return 'hour'
    return None
def reference_constraint(text):
    tokens=set(words(text));offsets={offset for offset,lexemes in [(-1,{'wczoraj','wczorajszy','wczorajsza','yesterday'}),(0,{'dzis','dzisiaj','dzisiejszego','today','teraz','now'}),(1,{'jutro','jutrzejszy','tomorrow'})] if tokens&lexemes}
    return next(iter(offsets)) if len(offsets)==1 else (None if not offsets else 'ambiguous')
class TimeModel(IntentModel):
    def __init__(self):
        super().__init__();self.head=nn.Sequential(nn.Linear(128,64),nn.Tanh(),nn.Linear(64,9))
class TimeMatrix:
    def __init__(self,root):self.root=Path(root);self.model=None
    @torch.inference_mode()
    def interpret(self,text):
        if len(words(text))>48:return None
        if self.model is None:
            torch.set_num_threads(1);folder=self.root/'artifacts/time_matrix';meta=json.loads((folder/'active.json').read_text());p=folder/'model.pt'
            if hashlib.sha256(p.read_bytes()).hexdigest()!=meta['sha256']:raise ValueError('Time matrix checksum mismatch')
            self.model=TimeModel();self.model.load_state_dict(torch.load(p,weights_only=True,map_location='cpu')['weights']);self.model.eval();self.meta=meta
        logits=self.model(features(text).unsqueeze(0))[0];p=logits[:6].softmax(-1);r=logits[6:].softmax(-1);i=int(p.argmax());offset=int(r.argmax())-1
        if FIELDS[i]=='other':return None
        return {'topic':'time','requested_field':FIELDS[i],'reference_day_offset':offset,'confidence':float(p[i]),'reference_confidence':float(r.max()),'method':'trained_field_reference_matrix','model_id':self.meta['model_id']}

def route(app,text,data):
    if not hasattr(app,'_time_matrix'):app._time_matrix=TimeMatrix(app.root)
    matrix=app._time_matrix.interpret(text)
    if matrix is None:return None
    from datetime import datetime,timedelta
    from zoneinfo import ZoneInfo
    en=data.get('response_language')=='en';field=matrix['requested_field']
    expected=field_constraint(text)
    if expected is None:return None
    matrix['lexical_field_constraint']=expected
    reference=reference_constraint(text);matrix['lexical_reference_constraint']=reference
    if field=='unsupported' or matrix['confidence']<app._time_matrix.meta['threshold'] or matrix['reference_confidence']<.85 or (expected and field!=expected) or (reference is not None and reference!=matrix['reference_day_offset']):
        return {'status':'needs_clarification','answer':'Which date or event do you mean?' if en else 'O jaką datę lub wydarzenie pytasz? Doprecyzuj odniesienie czasowe.','answer_language':'en' if en else 'pl','request_matrix':matrix}
    now=datetime.now(ZoneInfo('Europe/Warsaw'));day=now+timedelta(days=matrix['reference_day_offset'])
    names=['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'] if en else ['poniedziałek','wtorek','środa','czwartek','piątek','sobota','niedziela']
    value={'hour':now.strftime('%H:%M:%S'),'date':day.strftime('%Y-%m-%d'),'weekday':names[day.weekday()],'datetime':day.strftime('%Y-%m-%d')+' '+now.strftime('%H:%M:%S')}[field]
    # Validate the requested output field against the value produced by its tool.
    assert (field!='weekday' or value in names) and (field!='date' or len(value)==10)
    return {'status':'conversation_result','answer':value+(' (Europe/Warsaw)' if field in ('hour','datetime') else ''),'answer_language':'en' if en else 'pl','request_matrix':matrix,'time_result':{'field':field,'value':value,'source':'system_clock','timestamp':now.isoformat(),'timezone':'Europe/Warsaw','validated_field':True}}
