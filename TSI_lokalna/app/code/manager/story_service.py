"""Text problem solving without a dashboard or classroom server."""
from pathlib import Path
import json, os, subprocess, sys, uuid

ROOT = Path(__file__).resolve().parents[2]

def story(request):
 from native_reader import read
 result=read(request)
 if result is not None:return result
 result=_specialist_story(request)
 return result

def remembered_story(text):
 if not isinstance(text,str) or not 1<=len(text.strip())<=1000:return None
 from durable_memory import recall
 from continuous_learning import BOOK
 remembered=recall(text,book=BOOK);correction=remembered['correction']
 if correction['status'] in ('conflict','integrity_error'):return dict(status='needs_clarification',task_kind='persistent_memory',input=text,memory=correction,reason=correction['message'],issues=[{'message':correction['message']}])
 if correction['status']=='recalled':
  calculation=correction['calculation'];answer=calculation['expression']+' = '+calculation['result']
  return dict(calculation,status='solved',task_kind='persistent_memory',input=text,answers=[{'text':answer,'meaning_preserved':True}],verified=True,memory={k:v for k,v in correction.items() if k!='calculation'},meanings=remembered['meanings'])
 return None

def _specialist_story(request):
 from text_model import run_story
 text=request.get('description','')
 remembered=remembered_story(text)
 if remembered is not None:return remembered
 if request.get('language_bridge',True) is not False and os.environ.get('TSI_LANGUAGE_BRIDGE','1')!='0':
  from language_solver_bridge import parse as bridge_parse
  if bridge_parse(text)['status']=='analyzed':return language_bridge(dict(description=text,enabled=True))
 result=run_story(text,ROOT/'runtime/story'/uuid.uuid4().hex)
 if result.get('status') in ('unsupported','needs_clarification','needs_input') and isinstance(text,str) and 1<=len(text.strip())<=512:
  from durable_memory import DurableMemory
  with DurableMemory() as memory:memory.record_failure(text,{'status':result.get('status'),'reason':result.get('reason') or result.get('message')})
 if result.get('status') in ('unsupported','needs_clarification','needs_input') and isinstance(text,str) and 1<=len(text.strip())<=512:
  from learning_cases import LessonBook
  from continuous_learning import BOOK
  import sqlite3
  book=None
  try:
   book=LessonBook(BOOK)
   case=book.add(text,diagnostic={'task_kind':result.get('task_kind'),'reason':result.get('reason') or result.get('message'),'issues':result.get('issues')})
   result['lesson_case']={'id':case['id'],'status':case['status']}
  except (sqlite3.Error,OSError,ValueError):pass
  finally:
   if book:book.close()
 return result

def language_bridge(request):
 if request.get('enabled') is True:
  from native_reader import read
  result=read(request)
  if result is not None:return result
 if os.environ.get('TSI_LANGUAGE_BRIDGE','1')=='0' or request.get('enabled') is not True:return {'status':'disabled','message':'Eksperyment językowy jest wyłączony.'}
 text=request.get('description');style=request.get('style',0)
 remembered=remembered_story(text)
 if remembered is not None:return remembered
 if not isinstance(text,str) or not 1<=len(text.strip())<=1500:raise ValueError('Podaj opis o długości 1–1500 znaków.')
 if type(style) is not int or style not in (0,1):raise ValueError('Nieprawidłowy styl odpowiedzi.')
 worker="import json,sys,torch;torch.set_num_threads(1);from language_solver_bridge import LanguageSolverBridge;r=json.load(sys.stdin);print(json.dumps(LanguageSolverBridge().run(r['description'],r['style']),ensure_ascii=True))"
 try:completed=subprocess.run([sys.executable,'-B','-c',worker],cwd=ROOT/'code/manager',input=json.dumps({'description':text,'style':style}),capture_output=True,text=True,encoding='utf-8',timeout=45,check=True)
 except subprocess.TimeoutExpired:raise ValueError('Przekroczono limit 45 sekund. Uprość opis.')
 return dict(json.loads(completed.stdout),task_kind='language_solver_bridge')

