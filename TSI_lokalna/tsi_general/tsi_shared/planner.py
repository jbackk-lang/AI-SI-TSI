"""Concept matrix + precondition/effect planning for bounded local TSI skills."""
from pathlib import Path
import re,json,unicodedata
from functools import lru_cache
from types import MappingProxyType

ACTIONS={
 'derivative':{'requires':['expression'],'tool':'math.goal','operation':'derivative','check':'math_goal'},
 'integral':{'requires':['expression'],'tool':'math.goal','operation':'integral','check':'math_goal'},
 'definite':{'requires':['expression','lower','upper'],'tool':'math.goal','operation':'definite','check':'math_goal'},
 'equation':{'requires':['expression'],'tool':'math.goal','operation':'equation','check':'math_goal'},
 'determinant':{'requires':['matrix'],'tool':'math.goal','operation':'determinant','check':'math_goal'},
 'inverse':{'requires':['matrix'],'tool':'math.goal','operation':'inverse','check':'math_goal'},
 'verify_inverse':{'requires':['matrix','inverse'],'tool':'math.goal','operation':'verify_inverse','check':'math_goal'},
 'signal':{'requires':['values'],'tool':'signal.analyze','check':'signal_window'},
 'budget':{'requires':['context','today','profile'],'tool':'muz.budget','check':'budget_draft'},
}
PRODUCERS={'inverse':'inverse'}
MISSING={'expression':'Wzór lub równanie','matrix':'Pełna macierz','values':'Próbki sygnału',
         'lower':'Dolna granica całki','upper':'Górna granica całki','context':'Źródło danych budżetu',
         'today':'Data analizy budżetu','profile':'Profil budżetu'}

def fold(text):return ''.join(c for c in unicodedata.normalize('NFKD',text.casefold().replace('ł','l')) if not unicodedata.combining(c))

@lru_cache(maxsize=4)
def _dictionary(path,mtime_ns,size):
 data=json.loads(Path(path).read_text(encoding='utf-8'))
 return tuple(data['columns']),MappingProxyType({r['form']:tuple(r['vector']) for r in data['rows']})

class GoalPlanner:
 def __init__(self,core=None):
  path=Path(__file__).parent/'goal_dictionary.json';stat=path.stat()
  columns,self.rows=_dictionary(str(path),stat.st_mtime_ns,stat.st_size);self.columns=list(columns)
  self.core=core;self.schema=None
 def attach_schema(self):
  core=self.core
  service=core.handlers.get('evidence.check') if core is not None else None
  if hasattr(service,'language_schema'):
   self.schema=service.language_schema()
   if self.schema is not None:
    if self.schema.columns!=self.columns or self.schema.config['goals']!=list(ACTIONS):raise ValueError('Matrix schema does not match the planner.')
    expected=[[float(r in ACTIONS[g]['requires']) for r in self.schema.config['roles']] for g in ACTIONS]
    if self.schema.role_matrix()!=expected:raise ValueError('Requirement weights do not match the task contract.')

 def understand(self,text):
  prefix=text.split(':',1)[0]
  if len(prefix)>1500:raise ValueError('Polecenie jest za długie.')
  words=re.findall(r'[^\W\d_]+',fold(prefix));vectors=[list(self.rows.get(w,[0]*len(self.columns))) for w in words]
  active={c for i,c in enumerate(self.columns) if any(row[i] for row in vectors)}
  trace={'words':words,'columns':self.columns,'matrix':vectors,'concepts':sorted(active)}
  if not active & {'derivative','integral','equation','determinant','inverse','signal','budget','verify_inverse'}:
   return {'status':'needs_clarification','reason':'Nie ustalono obsługiwanego celu.','reading':trace}
  if 'verify_inverse' in active and 'inverse' not in active:
   return {'status':'not_applicable','reason':'matrix_product_is_not_inverse_verification','reading':trace}
  if active & {'conditional','explain','forbidden'}:
   return {'status':'needs_clarification','reason':'Polecenie zawiera negację, warunek, prośbę o objaśnienie lub działanie poza dostępnymi narzędziami.','reading':trace}
  if not active & {'compute','operator_verb'}:
   unknown=[w for w in words if w not in self.rows and w not in ('i','oraz','and','z','of','from','the','a','an','o','prosze','please')]
   if unknown:return {'status':'needs_clarification','reason':'Nie ustalono działania. Doprecyzuj, jaki wynik mam przygotować.','reading':trace}
  self.attach_schema()
  states=None
  if self.schema is not None:
   vectors,states=self.schema.read(words)
   trace['matrix']=vectors;trace['matrix_model']='compiled_weights_and_learned_role_recurrence'
  goal_names=tuple(ACTIONS)
  role='target';negative=False;facts=[];role_matrix=[]
  for index,(word,row) in enumerate(zip(words,vectors)):
   concepts={c for i,c in enumerate(self.columns) if row[i]}
   if word in ('ale','lecz','but','jednak','tylko'):
    role='target';negative=False
   if word in ('z','from','of'):role='source'
   if 'compute' in concepts or 'operator_verb' in concepts:role='target'
   if 'negative' in concepts:negative=not (index+1<len(words) and words[index+1] in ('tylko','only'))
   if states is not None:role='target' if states[index]<2 else 'source';negative=bool(states[index]%2)
   role_matrix.append(row+[int(role=='target'),int(role=='source'),int(not negative),int(negative)])
   for goal in goal_names:
    if goal in concepts and role=='target':facts.append({'entity':'request','relation':'requires','value':goal,'scope':'goal',
      'positive':not negative,'source':'request-token-'+str(index)})
  # Bind integral qualifiers to their own mention/clause; a negated or source
  # qualifier cannot modify a different requested integral.
  facts=[];used_qualifiers=set();boundaries={'ale','lecz','but','jednak','tylko','z','from','of','i','oraz','and'}
  for index,row in enumerate(role_matrix):
   concepts={c for j,c in enumerate(self.columns) if row[j]}
   if not row[-4]:continue
   for goal in goal_names:
    if goal=='definite' or goal not in concepts:continue
    selected=goal
    if goal=='integral':
     left=index
     while left>0:
      previous=left-1
      if words[previous] in boundaries or any(vectors[previous][self.columns.index(c)] for c in ('compute','operator_verb')):break
      left-=1
     right=index+1
     while right<len(words):
      if words[right] in boundaries or any(vectors[right][self.columns.index(c)] for c in ('compute','operator_verb')):break
      right+=1
     qualifiers={c for j in range(left,right) for c in ('definite','indefinite') if role_matrix[j][self.columns.index(c)] and role_matrix[j][-4] and role_matrix[j][-1]==row[-1]}
     used_qualifiers.update(j for j in range(left,right) if any(vectors[j][self.columns.index(c)] for c in ('definite','indefinite')))
     if len(qualifiers)>1:return {'status':'needs_clarification','reason':'Wskaż osobno całkę oznaczoną i nieoznaczoną oraz ich dane.','reading':trace}
     if 'definite' in qualifiers:selected='definite'
    facts.append({'entity':'request','relation':'requires','value':selected,'scope':'goal','positive':bool(row[-2]),'source':'request-token-'+str(index)})
  orphan=[j for j,row in enumerate(role_matrix) if row[-4] and row[-2] and any(row[self.columns.index(c)] for c in ('definite','indefinite')) and j not in used_qualifiers]
  if orphan:return {'status':'needs_clarification','reason':'Doprecyzuj, której całki dotyczy określenie oznaczona lub nieoznaczona.','reading':trace}
  trace['role_columns']=self.columns+['role_target','role_source','request_positive','request_negative'];trace['role_matrix']=role_matrix
  decisions=[];goals=[]
  for goal in goal_names:
   query={'entity':'request','relation':'requires','value':goal,'scope':'goal'}
   if self.core is not None and 'evidence.check' in self.core.handlers:
    decision=self.core.run({'schema':'tsi.task_matrix/1','goal':'evidence.check','interpretation':'explicit',
      'sources':['request-concept-matrix'],'slots':{'facts':facts,'query':query}})['result']
   else:
    signs={f['positive'] for f in facts if f['value']==goal}
    decision={'state':'T' if signs=={True} else 'F' if signs=={False} else 'U','reason':'supported' if signs=={True} else 'refuted' if signs=={False} else 'conflict' if len(signs)==2 else 'missing'}
   decisions.append({'goal':goal,'state':decision['state'],'reason':decision['reason'],
      'model_id':decision.get('model_id'),'neural_reason':decision.get('neural_reason'),'audit':decision.get('audit')})
   if decision['reason']=='conflict':return {'status':'needs_clarification','reason':'Polecenie zarazem wymaga i wyklucza ten sam cel: '+goal,'reading':trace}
   if decision['state']=='T':goals.append(goal)
  trace['goal_decisions']=decisions
  if 'verify_inverse' in goals and 'inverse' not in active:
   return {'status':'needs_clarification','reason':'Doprecyzuj, jakie macierze chcesz mnożyć.','reading':trace}
  if not goals:return {'status':'needs_clarification','reason':'Nie ustalono obsługiwanego celu. Podaj, jaki rezultat chcesz otrzymać.','reading':trace}
  return {'status':'understood','goals':list(dict.fromkeys(goals)),'reading':trace}

 def plan(self,text,context=None):
  if not isinstance(text,str) or not text.strip():raise ValueError('Podaj cel zadania.')
  understood=self.understand(text)
  if understood['status']!='understood':return understood
  inputs=dict(context or {});goals=understood['goals']
  # Mathematical data are literal source values, not guessed from missing slots.
  if ':' in text:
   body=text.split(':',1)[1].strip()
   if body:
    if all(g in ('determinant','inverse','verify_inverse') for g in goals):
     try:inputs['matrix']=json.loads(body)
     except json.JSONDecodeError:return {'status':'needs_data','goals':goals,'missing_roles':['matrix'],'questions':['Pełna macierz, np. [[1,2],[3,4]]'],'reading':understood['reading']}
    elif goals==['budget']:
     try:
      data=json.loads(body)
      if not isinstance(data,dict):raise ValueError()
      if 'records' in data:inputs['context']=data
      elif set(data)<= {'context','today','profile'} and 'context' in data:inputs.update(data)
      else:raise ValueError()
     except (ValueError,TypeError):
      return {'status':'needs_data','goals':goals,'missing_roles':['context'],'questions':['Dane budżetu w JSON z records lub context'],'reading':understood['reading']}
    elif goals==['signal']:

     try:inputs['values']=json.loads(body)
     except json.JSONDecodeError:return {'status':'needs_data','goals':goals,'missing_roles':['values'],'questions':['Tablica liczb z próbkami sygnału'],'reading':understood['reading']}
  if set(goals)<= {'derivative','integral','definite','equation'}:
   from .pending_task import expression
   from .request_math import read
   mathematical=read(text,expression)
   if mathematical['error']:
    return {'status':'needs_clarification','reason':mathematical['error'],'reading':understood['reading'],'inputs':inputs}
   inputs.update(mathematical['fields'])
   # Only an in-process pending-task binding can override the original request.
   # Its values were literally supplied by this session; ordinary context dicts
   # do not gain this authority, and serialization does not forge it.
   for key in getattr(context,'bound_fields',()):
    if key in ('expression','lower','upper'):inputs[key]=context[key]
   ranged=mathematical['range_requested'] or any(k in inputs for k in ('lower','upper'))
   explicit_indefinite=any(row[self.columns.index('indefinite')] and row[-4] and row[-2] for row in understood['reading'].get('role_matrix',[]))
   if ranged and explicit_indefinite:
    return {'status':'needs_clarification','reason':'Wybierz całkę oznaczoną z granicami albo nieoznaczoną bez granic.','reading':understood['reading'],'inputs':inputs}
   if ranged:
    if not any(g in ('integral','definite') for g in goals):
     return {'status':'needs_clarification','reason':'Doprecyzuj, do którego działania należą granice.','reading':understood['reading'],'inputs':inputs}
    goals=list(dict.fromkeys('definite' if g=='integral' else g for g in goals))
   understood['reading']['mathematical_data']={'fields':{k:inputs[k] for k in ('expression','lower','upper') if k in inputs},'range_requested':bool(ranged),'bound_followup':bool(getattr(context,'bound_fields',()))}
  # A result-reference sequence needs role binding, not silent reuse of the
  # original expression. Until supplied, make the ambiguity explicit.
  if 'previous' in understood['reading']['concepts'] and re.search(r'\b(potem|nastepnie|then|previous)\b',fold(text.split(':',1)[0])):
   return {'status':'needs_clarification','reason':'Zależność od poprzedniego wyniku wymaga wskazania danych i kolejności kroków.','reading':understood['reading']}
  additive=bool(re.search(r'\b(?:nie\s+tylko|not\s+only)\b.+\b(?:ale|lecz|but)\b',fold(text.split(':',1)[0])))
  if len(goals)>1 and set(goals) != {'inverse','verify_inverse'} and not additive and not re.search(r'\b(i|oraz|and)\b',fold(text.split(':',1)[0])):
   return {'status':'needs_clarification','reason':'Wskaż, czy działania są osobne, czy wynik jednego jest wejściem następnego.','reading':understood['reading']}
  available={key:{'$input':key} for key in inputs};steps=[];missing=set();visiting=set();achieved=set()
  def achieve(goal):
   if goal in achieved:return
   if goal in visiting:raise ValueError('Cykliczna zależność celów.')
   visiting.add(goal);action=ACTIONS[goal]
   required=self.schema.required([goal]) if self.schema is not None else action['requires']
   for role in required:
    if role not in available:
     if role in PRODUCERS:achieve(PRODUCERS[role])
     else:missing.add(role)
   if missing:visiting.remove(goal);return
   slots={role:available[role] for role in required}
   if action['tool']=='math.goal':slots={'operation':action['operation'],'params':slots}
   if goal=='budget':slots['command']=text
   step_id='s'+str(len(steps)+1)
   request={'schema':'tsi.task_matrix/1','goal':action['tool'],'interpretation':'confirmed',
            'sources':['explicit-request-and-context'],'slots':slots}
   steps.append({'id':step_id,'request':request,'verify':action['check'],'effect':'read_only'})
   available[goal]={'$step':step_id+'.result.value'}
   achieved.add(goal)
   visiting.remove(goal)
  for goal in goals:achieve(goal)
  role_columns=sorted({r for action in ACTIONS.values() for r in action['requires']})
  output_matrix={'goal_columns':list(ACTIONS),'goal_vector':[int(g in goals) for g in ACTIONS],
   'role_columns':role_columns,'required_role_matrix':self.schema.role_matrix() if self.schema is not None else [[int(r in ACTIONS[g]['requires']) for r in role_columns] for g in ACTIONS],
   'available_role_vector':[int(r in inputs) for r in role_columns],
   'step_ids':[s['id'] for s in steps],
   'dependency_matrix':[[int(('"$step": "'+other['id']+'.') in json.dumps(s['request'])) for other in steps] for s in steps]}
  if missing:return {'status':'needs_data','inputs':inputs,'goals':goals,'missing_roles':sorted(missing),'missing_values':{k:None for k in missing},'questions':[MISSING.get(k,k) for k in sorted(missing)],'reading':understood['reading'],'output_matrix':output_matrix}
  return {'status':'planned','plan':{'schema':'tsi.workflow/1','goal':text,'steps':steps},'output_matrix':output_matrix,
          'inputs':inputs,'goals':goals,'reading':understood['reading'],
          'planning':'concept_matrix_and_precondition_effect_search'}
