"""Bind explicitly supplied follow-ups to missing roles of a pending task."""
import json,re

KEY='pending_tool_task_v1'

class TaskBindings(dict):
 def __init__(self,values):
  super().__init__(values);self.bound_fields=frozenset(k for k in values if k in ('expression','lower','upper'))

def expression(text):
 value=text.strip().rstrip('?.').replace('−','-').replace('×','*').replace('÷','/').replace('π','pi').replace('²','^2').replace('³','^3')
 value=re.sub(r'(?i)^(?:chodzi o|mam na myśli|mam na mysli|wzór(?: to| jest)?|wzor(?: to| jest)?|funkcja(?: to| jest)?|the expression is|the formula is|I mean)\s*:?\s+','',value).strip()
 value=re.sub(r'\b([xyzXYZ])\s+(?:kwadrat|do kwadratu|squared)\b',r'\1^2',value,flags=re.I)
 value=re.sub(r'\b([xyzXYZ])\s+(?:sześcian|do sześcianu|cubed)\b',r'\1^3',value,flags=re.I)
 value=re.sub(r'\b[XYZ]\b',lambda m:m[0].lower(),value)
 names=set(re.findall(r'[A-Za-z_]+',value))
 allowed=set('x y z pi e sin cos tan sqrt log exp abs'.split())
 if not value or len(value)>180 or names-allowed or not re.fullmatch(r'[A-Za-z0-9_\s.,+*/()^=\-]+',value):return None
 if not re.search(r'[0-9xyz]',value) and value not in ('pi','e'):return None
 return value

def inline_expression(text):
 # This reads a complete operation phrase, not arbitrary prose after an action.
 m=re.fullmatch(r'(?is)\s*(?:(?:oblicz|policz|wyznacz|rozwiąż|rozwiaz|calculate|compute|solve)\s+)?(?:całk[aęi]|calk[aei]|całkę nieoznaczoną|całkę oznaczoną|pochodn[ąaęe]|integral|integrate|derivative|differentiate|równanie|rownanie)(?:\s+(?:z|of))?\s+(.+)',text)
 return expression(m[1]) if m else None

class PendingTask:
 def __init__(self,store):self.store=store
 def load(self,session):
  value=self.store.state(session,KEY)
  if value is not None:return value
  # Recover an outstanding pre-upgrade clarification; unrelated fallback output is not a completion.
  value={}
  for row in reversed(self.store.history(session)):
   result=row['response'];planning=result.get('planning',{})
   if result.get('dialogue',{}).get('intent')=='reset':break
   if result.get('task_kind')!='language_solver_bridge':continue
   if planning.get('status')=='needs_data':value=self.record(row['request']['text'],planning)
   break
  self.store.state(session,KEY,value);return value
 def record(self,text,plan):return dict(text=text,goals=plan.get('goals',[]),missing=plan.get('missing_roles',[]),inputs=plan.get('inputs',{}))
 def remember(self,session,text,result):
  plan=result.get('planning',{})
  if plan.get('status')=='needs_data':self.store.state(session,KEY,self.record(text,plan))
  elif plan.get('status')=='planned' and result.get('verified'):self.store.state(session,KEY,{})
 def bind(self,session,text,context):
  pending=self.load(session)
  if not pending:return text,context,None
  if text.strip().casefold().strip('.!') in ('anuluj','anuluj zadanie','cancel','cancel task'):
   self.store.state(session,KEY,{});return text,context,'cancelled'
  roles=pending['missing'];given={}
  if 'expression' in roles:
   value=expression(text)
   if value is not None:given['expression']=value
  if 'matrix' in roles:
   try:
    value=json.loads(text)
    if isinstance(value,list) and value and all(isinstance(row,list) for row in value):given['matrix']=value
   except (ValueError,TypeError):pass
  if 'values' in roles:
   try:
    value=json.loads(text)
    if isinstance(value,list) and value and all(type(v) in (int,float) for v in value):given['values']=value
   except (ValueError,TypeError):pass
  bounds=re.fullmatch(r'(?is)\s*(?:od|from)\s+(.+?)\s+(?:do|to)\s+(.+?)\s*',text)
  if bounds:
   for key,raw in zip(('lower','upper'),bounds.groups()):
    value=expression(raw)
    if value is not None and (key in roles or any(g in ('integral','definite') for g in pending.get('goals',[]))):given[key]=value
  if len(roles)==1 and roles[0] in ('lower','upper'):
   value=expression(text)
   if value is not None:given[roles[0]]=value
  if not given:return text,context,None
  return pending['text'],TaskBindings({**pending['inputs'],**(context or {}),**given}),dict(original_request=pending['text'],supplied_roles=sorted(given))
