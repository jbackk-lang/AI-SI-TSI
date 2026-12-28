"""Check a learned action proposal against a complete role/operation contract."""
import re
from plan_reader import parse,expression,fold
ROLES={'add':['first_addend','second_addend'],'subtract_from':['subtrahend','minuend'],'multiply':['factor','factor'],'divide':['dividend','divisor'],'multiply_add':['factor','factor','added_value'],'multiply_subtract':['factor','factor','subtracted_value'],'add_multiply':['first_addend','second_addend','multiplier'],'subtract_divide':['subtrahend','minuend','divisor'],'change':['count','unit_price','paid']}
class LanguageConstraintSolver:
 def solve(self,text,proposal):
  frame=parse(text)
  if frame is None:
   t=fold(text);issues=[]
   if re.search(r'\b(?:nie|not|never)\b',t):issues.append({'constraint':'negation_scope','message':'Polecenie zawiera negację; nie potwierdzono działania, które wolno wykonać.'})
   if re.search(r'\b(?:albo|lub|or|if|jesli)\b',t):issues.append({'constraint':'alternatives','message':'Podano alternatywę lub warunek zamiast jednego planu.'})
   if not issues and re.search(r'ile reszty|how much change',t) and len(re.findall(r'-?\d+(?:[.,]\d+)?',t))<3:issues=[{'constraint':'paid_amount','message':'Brakuje kwoty zapłaty. Ile zapłacono za zakupy?'}]
   if not issues:issues=[{'constraint':'complete_frame','message':'Nie potwierdzono pełnego działania i wszystkich ról liczb.'}]
   return {'status':'needs_clarification','issues':issues,'executed':False}
  if proposal['label']!=frame['operator'] or proposal['confidence']<.60:
   return {'status':'needs_clarification','issues':[{'constraint':'learned_proposal_agreement','message':'Czytnik i struktura polecenia nie wskazują zgodnie tej samej operacji.'}],'frame':frame,'proposal':proposal,'executed':False}
  values=frame['values'];roles=[{'role':role,'value':value} for role,value in zip(ROLES[frame['operator']],values)]
  if frame['operator'] in ('divide','subtract_divide') and float(values[-1])==0:return {'status':'needs_clarification','issues':[{'constraint':'nonzero_divisor','message':'Dzielnik wynosi zero. Podaj niezerowy dzielnik.'}],'roles':roles,'executed':False}
  return {'status':'confirmed','operator':frame['operator'],'roles':roles,'expression':expression(frame),'proposal':proposal,'constraints':['complete_clause_match','operand_roles_preserved','operation_order_preserved','learned_operator_agrees','numeric_values_preserved'],'executed':False}
