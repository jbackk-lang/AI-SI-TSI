"""Adopted capabilities coordinated by a newly trained auxiliary selector."""
from pathlib import Path
import json,re
from command_reader import scientific
from plan_reader import parse,fold
from language_constraints import LanguageConstraintSolver
class SkillsService:
 def __init__(self,app):self.app=app;self.root=app.root;self._head=None;self.solver=LanguageConstraintSolver()
 def head(self):
  if self._head is None:
   import torch
   torch.set_num_threads(1)
   from skill_head import SkillHead
   self._head=SkillHead(self.root)
  return self._head
 def operand(self,text):
  from operand_reader import OperandReader
  if not hasattr(self,'_operand'):self._operand=OperandReader(self.root)
  return self._operand.read(text)
 def plan(self,text):
  learned=self.operand(text)
  if learned is not None:
   result=self.app.worker({'operation':'calculation','text':learned['expression']})
   result['learned_reading']=learned
   result['language_validation']={'status':'model_confirmed','expression':learned['expression'],'roles':[{'role':'left_operand','value':learned['values'][0]},{'role':'right_operand','value':learned['values'][1]}],'executed':True,'semantic_verification':'learned_operation_and_pointers; numeric verification does not prove arbitrary text interpretation'}
   return result
  proposal=self.head().predict(text);checked=self.solver.solve(text,proposal)
  if checked['status']!='confirmed':return dict(status='needs_clarification',answer=checked['issues'][0]['message'],language_validation=checked)
  result=self.app.worker({'operation':'calculation','text':checked['expression']});checked['executed']=True;result['language_validation']=checked;result['skill_model']=proposal['model_id'];return result
 def code(self,text):
  t=fold(text)
  if re.search(r'\b(delete|remove files|folder|network|socket|subprocess|shell|install|nie|not|descending|malejaco)\b',t):return dict(status='needs_clarification',answer='Dostępne są sprawdzone przykłady funkcji. Doprecyzuj operację na danych i oczekiwany wynik.')
  proposal=self.head().predict(text)
  if not proposal['label'].startswith('code:') or proposal['confidence']<.70 or proposal['similarity']<.35:return dict(status='needs_clarification',answer='Nie potwierdzono zgodności z katalogiem przykładów programistycznych.',skill_selection=proposal)
  catalog=json.loads((self.root/'data/programming_examples.json').read_text(encoding='utf-8'));item=next(v for v in catalog if v['id']==proposal['label'][5:])
  contracts={'unique':r'duplica|duplik|unikal|powtor|distinct|unique|repeated','frequency':r'frequen|wystap|count|liczb.*wyst','sort':r'\bsort|sortuj|posort|rosnaco|ascending','palindrome':r'palindrom','factorial':r'factorial|silni','prime':r'prime|pierwsz','flatten':r'flatten|splaszcz|nested|zagniezd','chunks':r'chunk|porcj|partie|split.*list|podziel.*list','json':r'json','binary':r'binar|binary|bisect|bisek|sorted.*index'}
  if not re.search(contracts[item['id']],t):return dict(status='needs_clarification',answer='Brakuje potwierdzenia rodzaju operacji programistycznej. Podaj zadanie dotyczące funkcji i danych.',skill_selection=proposal)
  return dict(status='reviewed_example',answer=item['code'],code=item['code'],id=item['id'],title=item['title'],source=item['source'],scope=item['scope'],skill_selection=proposal,code_executed=False)
 def graph(self,text,data,session):
  from relation_graph import Conversation
  graph=Conversation();state=self.app.store.state(session,'relation_graph')
  if state:
   graph.facts=state.get('facts',{});graph.pending=state.get('pending');graph.journal=state.get('journal',[])
  action=data.get('action','submit')
  if action=='submit':
   m=re.fullmatch(r'(?is)(?:potwierdź relację|potwierdz relacje|confirm relation):\s*(.+)',text)
   if m:action='confirm';data={**data,'source':m[1].strip()}
   m=re.fullmatch(r'(?i)(?:idź od|idz od|follow)\s+([A-Za-z-]+)\s+(?:przez\s+)?(\d+)\s+(?:relacje|relacji|links?)',text)
   if m:action='follow';data={**data,'name':m[1],'hops':int(m[2])}
  if action=='submit':
   if len(text)>500:raise ValueError('Opis relacji może mieć do 500 znaków.')
   result=graph.submit(text)
   result['answer']=(result['status']+': '+result['source']+' -> '+result['target']+'. Czeka na potwierdzenie źródłem.') if 'source' in result else 'Doprecyzuj relację między nazwanymi elementami.'
   if result['status']=='clarification':result['status']='needs_clarification'
  elif action=='confirm':graph.confirm(data.get('source',''));result=dict(status='graph_confirmed',answer='Zapisano relację wraz ze źródłem potwierdzenia.')
  elif action=='follow':
   result=graph.follow(data.get('name',''),data.get('hops',1));result['answer']=str(result.get('answer') or {'missing':'Brak potwierdzonej relacji.','conflict':'Zapisane relacje są sprzeczne.'}.get(result['status'],result['status']))
  elif action=='resolve':graph.resolve(data.get('name'),data.get('target'),data.get('source'));result=dict(status='graph_resolved',answer='Zapisano wskazane rozstrzygnięcie.')
  else:raise ValueError('Wybierz operację na relacjach.')
  self.app.store.state(session,'relation_graph',dict(facts=graph.facts,pending=graph.pending,journal=graph.journal));return result
 def calculation(self,text,explicit_only=False):
  frame=parse(text)
  if frame is not None:
   from plan_reader import expression
   if frame['operator'] in ('divide','subtract_divide') and float(frame['values'][-1])==0:return dict(status='needs_clarification',answer='Dzielnik wynosi zero. Podaj niezerowy dzielnik.')
   result=self.app.worker(dict(operation='calculation',text=expression(frame)))
   result['language_validation']=dict(status='confirmed',method='complete_arithmetic_grammar',operator=frame['operator'],values=frame['values'],expression=expression(frame),executed=True)
   return result
  command=scientific(text)
  if command:return self.app.worker(dict(operation='scientific',command=command))
  if not explicit_only and self.operand(text) is not None:return self.plan(text)
  if re.fullmatch(r'[\d\s.,+*/()^²³×÷−=x-]+',text) and re.search(r'\d',text):return self.app.worker(dict(operation='calculation',text=text))
  return None
 def auto(self,text,data,session):
  if re.match(r'(?i)^(zapami[eę]taj|przypomnij|pami[eę][cć]|zadanie|daty|[zź]r[oó]d[lł]o|fakty)\s*:',text):return None
  command=scientific(text)
  if command:return self.app.worker(dict(operation='scientific',command=command))
  if self.operand(text) is not None:return self.plan(text)
  if parse(text):return self.plan(text)
  if re.match(r'(?i)^(?:(?:do not|nie|please|prosze)\s+)?(?:add|subtract|multiply|divide|dodaj|odejmij|pomnoz|podziel|kupiono|i bought)\b',fold(text)) and re.search(r'\d',text):
   checked=self.solver.solve(text,{'label':'clarify','confidence':0});return dict(status='needs_clarification',answer=checked['issues'][0]['message'],language_validation=checked)
  if re.match(r'(?i)^(potwierd[zź] relacj|confirm relation|id[zź] od|follow )',text):return self.graph(text,data,session)
  from relation_graph import interpret
  if interpret(text)['status']!='clarification':return self.graph(text,data,session)
  if re.search(r'(?i)\b(sort|sorting|duplicate|duplicates|palindrome|frequency|suma listy|sortuj|duplikat\w*)\b',text):return self.code(text)
  return None
