"""Single command owner: task matrix -> one solver call -> checked neural emission."""
import json,sqlite3,subprocess,sys,threading
from pathlib import Path
from contextlib import closing
from .task_planner import GoalPlanner,ACTIONS
from .pending_task import PendingTask,inline_expression

NAMES={'integral':('Funkcja pierwotna','Antiderivative'),'definite':('Całka oznaczona','Definite integral'),'derivative':('Pochodna','Derivative'),'equation':('Rozwiązania','Solutions'),'determinant':('Wyznacznik','Determinant'),'inverse':('Macierz odwrotna','Inverse matrix'),'verify_inverse':('Sprawdzenie odwrotności','Inverse verification'),'budget':('Plan budżetu','Budget plan')}
QUESTIONS={'expression':('wzór lub równanie','expression or equation'),'matrix':('pełna macierz','complete matrix'),'lower':('dolna granica','lower bound'),'upper':('górna granica','upper bound'),'context':('historia przychodów i wydatków oraz aktualne saldo','income and expense history and current balance'),'today':('data analizy','analysis date'),'profile':('założenia planu','plan assumptions'),'values':('próbki sygnału','signal samples')}

class TaskMemory:
 def __init__(self,path=None):self.path=Path(path) if path else None;self.data={}
 def state(self,session,key,value=None):
  if not self.path:
   if value is not None:self.data[session,key]=value
   return self.data.get((session,key))
  self.path.parent.mkdir(parents=True,exist_ok=True)
  with closing(sqlite3.connect(self.path,timeout=10)) as db,db:
   db.execute('CREATE TABLE IF NOT EXISTS task_state(session TEXT,key TEXT,value TEXT,PRIMARY KEY(session,key))')
   if value is not None:db.execute('INSERT OR REPLACE INTO task_state VALUES(?,?,?)',(session,key,json.dumps(value,ensure_ascii=False)));return value
   row=db.execute('SELECT value FROM task_state WHERE session=? AND key=?',(session,key)).fetchone();return json.loads(row[0]) if row else None
 def history(self,session):return []

def solve(operation,params,command=''):
 request=json.dumps(dict(operation=operation,params=params,command=command),ensure_ascii=False)
 if len(request.encode())>200000:raise ValueError('Task exceeds local solver input limit')
 process=subprocess.run([sys.executable,'-X','utf8','-B',str(Path(__file__).with_name('task_worker.py'))],input=request,text=True,encoding='utf-8',capture_output=True,timeout=45,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
 try:out=json.loads(process.stdout)
 except ValueError:raise ValueError('Local solver did not return a complete result') from None
 if process.returncode or out.get('error'):raise ValueError(out.get('error','Local solver failed'))
 return out

class ApplicationTasks:
 def __init__(self,memory=None,executor=solve):self.planner=GoalPlanner();self.memory=memory or TaskMemory();self.pending=PendingTask(self.memory);self.executor=executor;self.lock=threading.RLock()
 def reply(self,text,render,context=None,session='local',language='pl',prepared=None):
  if language not in ('pl','en'):raise ValueError('Use pl or en')
  if not isinstance(session,str) or not 1<=len(session)<=120:raise ValueError('Invalid conversation identifier')
  en=language=='en';trace=dict(command_owners=1,planner_calls=0,solver_calls=0,verification_calls=0,structured_request=prepared is not None)
  def output(status,label,value,**extra):
   result=render({'label':label,'value':value},steps=[{'field':'label'},{'literal':': '},{'field':'value'}])
   # A decoder error is preserved; there is no replacement with a reference sentence.
   if result.get('status')=='constructed':result['status']=status
   return {**result,**extra,'task_trace':trace,'answer_language':language}
  with self.lock:
   continuation=None
   if prepared is not None:
    if not isinstance(prepared,dict) or set(prepared)!={'operation','params'} or prepared['operation'] not in ACTIONS or not isinstance(prepared['params'],dict):raise ValueError('Explicit operation and parameters required')
    goal=prepared['operation'];required=ACTIONS[goal]['requires'];given=prepared['params'];missing=[r for r in required if r not in given or given[r] is None or given[r]=='']
    if set(given)-set(required):raise ValueError('Unexpected task parameter')
    planned=dict(status='needs_data' if missing else 'planned',goals=[goal],inputs=given,missing_roles=missing)
   else:
    text,context,continuation=self.pending.bind(session,text,context)
    if continuation=='cancelled':return output('cancelled','Task' if en else 'Zadanie','cancelled' if en else 'anulowane')
    planned=self.planner.plan(text,context);trace['planner_calls']+=1
    if planned['status']=='needs_data' and 'expression' in planned.get('missing_roles',[]):
     expr=inline_expression(text)
     if expr is not None:planned=self.planner.plan(text,{**planned.get('inputs',{}),**(context or {}),'expression':expr});trace['planner_calls']+=1
   if planned['status']=='needs_data':
    self.pending.remember(session,text,{'planning':planned})
    value=', '.join(QUESTIONS.get(r,(r,r))[int(en)] for r in planned['missing_roles'])
    return output('needs_data','Provide' if en else 'Uzupełnij',value,missing_roles=planned['missing_roles'],planning=planned,task_continuation=continuation,verified=False)
   if planned['status']!='planned':
    concepts=set(planned.get('reading',{}).get('concepts',[]))
    if not concepts.intersection(ACTIONS):return None
    return output('needs_instruction','Clarify' if en else 'Doprecyzuj','operation and its conditions' if en else planned.get('reason','działanie i jego warunki'),planning=planned,verified=False)
   goals=planned['goals']
   if any(g not in NAMES for g in goals):return output('needs_tool','Tool' if en else 'Narzędzie','not connected for this operation' if en else 'brak połączenia dla tego działania',verified=False)
   values=dict(planned['inputs']);parts=[];evidence=[]
   for goal in goals:
    params={r:values[r] for r in ACTIONS[goal]['requires']};trace['solver_calls']+=1
    try:solved=self.executor(goal,params,text)
    except (ValueError,OSError,subprocess.TimeoutExpired) as error:return output('needs_data','Cannot complete' if en else 'Nie mogę dokończyć',str(error),verified=False)
    trace['verification_calls']+=1;record=solved['result'];check=solved['check'];evidence.append(dict(operation=goal,result=record,verification=check))
    if not check.get('passed'):return output('verification_failed','Check' if en else 'Kontrola',str(check.get('reason','failed')),verified=False,tool_evidence=evidence)
    if goal=='budget':
     if record.get('missing_data'):return output('needs_data','Provide' if en else 'Uzupełnij',', '.join({'aktualne saldo':'current balance','potwierdzenie aktualnego salda':'confirmation of current balance','historia codziennych wydatkow na zycie':'daily living expense history'}.get(value,value) if en else value for value in record['missing_data']),missing_roles=record['missing_data'],verified=False,tool_evidence=evidence)
     from .budget_view import describe
     value=describe(record,language);label=NAMES[goal][int(en)]
    else:
     value=record['value'];values[goal]=value;label=NAMES[goal][int(en)]
     if not isinstance(value,str):value=json.dumps(value,ensure_ascii=False)
    parts.append((label,value))
   data={};steps=[]
   for i,(label,value) in enumerate(parts):
    if i:steps.append({'literal':'\n'})
    data['label'+str(i)]=label;data['value'+str(i)]=value;steps.extend([{'field':'label'+str(i)},{'literal':': '},{'field':'value'+str(i)}])
   result=render(data,steps=steps)
   if result.get('status')=='constructed':result['status']='solved';self.pending.remember(session,text,{'planning':dict(status='planned'),'verified':True})
   return {**result,'verified':result.get('status')=='solved','task_trace':trace,'planning':planned,'task_continuation':continuation,'tool_evidence':evidence,'answer_language':language}
