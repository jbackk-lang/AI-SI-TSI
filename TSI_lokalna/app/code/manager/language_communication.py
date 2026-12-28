"""Experimental master controller for audited reading and text production.
Explicit closed-grammar routes; no silent fallback to a general language model.
"""
from pathlib import Path
import argparse,json
from language_matrix_layers import SentenceMatrixController
from slot_copy_language import parse,validate_frame,load,speak_text

class LanguageCommunication:
 def __init__(self,checkpoint=None):
  self.controller=SentenceMatrixController();self.checkpoint=Path(checkpoint) if checkpoint else None;self._writer=None
 def analyze(self,text):
  if not isinstance(text,str):return dict(status='needs_clarification',message='Polecenie musi być tekstem.')
  quantity=parse(text)
  if quantity['status']=='analyzed':return dict(schema='tsi.language_communication/1',status='analyzed',master_matrix=1,route='quantity_grammar',input=text,meaning=quantity['frame'],evidence=dict(plan=quantity['plan'],coverage='entire normalized sentence matched; compatible unit dimension'))
  imperative=self.controller.analyze(text)
  if imperative['status']=='analyzed':return dict(schema='tsi.language_communication/1',status='analyzed',master_matrix=1,route='sentence_matrix',input=text,meaning=dict(constraints=imperative['constraints']),evidence=imperative)
  return dict(schema='tsi.language_communication/1',status='needs_clarification',master_matrix=1,input=text,message='Nie potwierdzono całej treści. Obsługiwane są wybrane polecenia o częściach pudełka oraz kontrolowane zdania o wielkościach. Nie pomijam dodatkowych warunków.',routes_tried=['quantity_grammar','sentence_matrix'])
 def compose(self,frame,style=0):
  try:validate_frame(frame)
  except ValueError as error:return dict(status='needs_clarification',message=str(error))
  if self._writer is None:
   try:
    if self.checkpoint:self._writer=load(self.checkpoint)
    else:
     from active_language_writer import load_active
     self._writer=load_active()
   except (OSError,RuntimeError,KeyError,ValueError) as error:return dict(status='model_unavailable',message='Nie można wczytać osobnego modelu piszącego.',error_type=type(error).__name__)
  return speak_text(*self._writer,frame,style)
 def respond(self,text,facts=None,style=0):
  if facts is not None and not isinstance(facts,dict):return dict(status='invalid_fact',message='Dane muszą być obiektem z nazwanymi wielkościami.')
  read=self.analyze(text)
  if read['status']!='analyzed':return read
  if read['route']!='quantity_grammar':return dict(status='analyzed',reading=read,message='Potwierdzono strukturę polecenia. Ten eksperyment nie wykonuje działań w aktywnym TSI.')
  frame=read['meaning']
  if frame['mode']=='question':
   known=(facts or {}).get(frame['entity'])
   if known is None:reply=dict(frame,mode='clarification',value=None)
   else:
    try:known=validate_frame(known)
    except ValueError as error:return dict(status='invalid_fact',reading=read,message=str(error))
    if known['entity']!=frame['entity'] or known['mode']!='statement' or known['unit']!=frame['unit']:return dict(status='needs_clarification',reading=read,message='Dostępna dana nie odpowiada pytanej wielkości i jednostce. Nie przeliczam jednostek w tym eksperymencie.')
    reply=known
  else:reply=frame
  return dict(reading=read,response=self.compose(reply,style),facts_changed=False,scope='Experimental text only; no model updating, arithmetic, unit conversion or audio.')

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('text',nargs='?');p.add_argument('--frame');p.add_argument('--facts');p.add_argument('--checkpoint',type=Path);p.add_argument('--style',type=int,default=0);a=p.parse_args();c=LanguageCommunication(a.checkpoint)
 result=c.compose(json.loads(a.frame),a.style) if a.frame else c.respond(a.text or '',json.loads(a.facts) if a.facts else None,a.style)
 print(json.dumps(result,ensure_ascii=False,indent=2))
