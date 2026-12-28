"""Loopback-only dashboard for the local TSI package."""
from pathlib import Path
import os,sys,json,threading,uuid,argparse,math,subprocess,socket
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
ROOT=Path(__file__).resolve().parents[2]/'app'
os.chdir(ROOT);sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'code/manager'))
from input_validation import validate,InputError
lock=threading.Lock();manager=None

def normalize(expression):
 for old,new in [('−','-'),('×','*'),('÷','/'),('²','**2'),('³','**3'),('π','pi'),('^','**')]:expression=expression.replace(old,new)
 from math_notation import implicit
 expression=implicit(expression)[0]
 if '=' in expression:
  if expression.count('=')!=1:raise ValueError('Podaj jedno równanie.')
  lhs,rhs=expression.split('=');expression=f'({lhs})-({rhs})'
 return expression

def solve(request):
 global manager
 text=request.get('instruction','');expression=request.get('expression','')
 if not isinstance(text,str) or not text.strip() or len(text)>256:raise ValueError('Polecenie musi mieć od1 do256 znaków.')
 if not isinstance(expression,str) or len(expression)>512:raise ValueError('Wyrażenie jest zbyt długie.')
 low=float(request.get('x_min',-10));high=float(request.get('x_max',10))
 if not math.isfinite(low) or not math.isfinite(high) or low>=high:raise ValueError('Podaj poprawny przedział wykresu.')
 from linear_tool import run as solve_affine
 affine=solve_affine(request)
 if affine is not None:return affine
 from workspace_analysis import run as analysis_workspace
 analysis=analysis_workspace(request,equation_study)
 if analysis is not None:return analysis
 from workspace_fast import run as fast_workspace
 fast=fast_workspace(request,normalize(expression))
 if fast is not None:return fast
 with lock:
  if manager is None:
   from runtime import ExperimentalManager
   manager=ExperimentalManager()
  result=manager.run(dict(instruction=text,expression=normalize(expression),variable='x',x_min=low,x_max=high),ROOT/'runtime/dashboard'/uuid.uuid4().hex)
 inner=result.get('result',{});tool=inner.get('tool_result',{});plot=tool.get('plot',inner.get('plot_data',{}))
 names={'solve':'Rozwiązanie równania','solve_plot':'Rozwiązanie i wykres','plot':'Sam wykres','clarify':'Doprecyzowanie celu','unsupported':'Cel poza możliwościami'}
 status=result['execution_status'];evidence=tool.get('evidence',[])
 proof='✓ Sprawdzone podstawieniem · reszta0' if evidence and all(r['zero_residual'] for r in evidence) else '✓ Wykres bez szukania pierwiastków' if status=='completed' and result.get('predicted_intent')=='plot' else 'Doprecyzuj cel lub uzupełnij wyrażenie.' if status=='needs_input' else 'To zadanie jest poza możliwościami menedżera.'
 return dict(status='Wykonano' if status=='completed' else 'Potrzebne dane' if status=='needs_input' else 'Poza zakresem',intent=names.get(result.get('predicted_intent'),'Uzupełnij dane'),equation=expression+(' = 0' if result.get('predicted_intent') in ('solve','solve_plot') and '=' not in expression else ''),solutions=tool.get('solver',{}).get('solutions',[]),points=[dict(x=x,y=y) for x,y in zip(plot.get('xs',[]),plot.get('ys',[]))],proof=proof,source='Rzeczywiste obliczenie lokalnego walidatora. Sprawdzenie podstawienia nie dowodzi kompletności wszystkich rozwiązań.')

def equation_study(request):
 # Persistent mathematical worker: reuse the imported analyser and its parser.
 # The client watchdog bounds this operation; neural signal reading stays isolated.
 if request.get("learned_signal") is not True:
  from equation_analysis import analyze
  return analyze(request)
 try:
  worker=subprocess.run([sys.executable,'-X','utf8','-B',str(ROOT/'code/manager/equation_analysis.py')],input=json.dumps(request),capture_output=True,text=True,encoding='utf-8',timeout=45 if request.get('learned_signal') is True else 30,env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1'))
 except subprocess.TimeoutExpired:raise ValueError('Analiza przekroczyła limit czasu. Uprość wzór lub wyłącz dodatkowy odczyt TSI. / Analysis timed out. Simplify the expression or disable additional TSI reading.')
 if worker.returncode:raise ValueError('Nie udało się wykonać analizy. / Analysis could not be completed.')
 result=json.loads(worker.stdout)
 if result.get('error'):raise ValueError(result['error'])
 return result


def equation_import(request):
 try:
  worker=subprocess.run([sys.executable,'-X','utf8','-B',str(ROOT/'code/manager/equation_import.py')],input=json.dumps(request),capture_output=True,text=True,encoding='utf-8',timeout=50)
 except subprocess.TimeoutExpired:raise ValueError('Odczyt przekroczył limit czasu. / Import timed out.')
 if worker.returncode:raise ValueError('Nie udało się odczytać pliku. / File could not be read.')
 result=json.loads(worker.stdout)
 if result.get('error'):raise ValueError(result['error'])
 return result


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

def quantum_linear(request):
 env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
 try:
  completed=subprocess.run([sys.executable,'-B','quantum_linear.py'],cwd=ROOT/'code/manager',input=json.dumps(request),capture_output=True,text=True,encoding='utf-8',timeout=30,check=True,env=env)
 except subprocess.TimeoutExpired:raise ValueError('Symulacja przekroczyła limit 30 sekund.')
 except subprocess.CalledProcessError:raise ValueError('Symulator nie uruchomił się. Sprawdź lokalne zależności NumPy, SciPy i SymPy.')
 return json.loads(completed.stdout)

def vocabulary(request):
 from meaning_lexicon import stats,teach,explain
 with lock:
  if request.get('action')=='explain':
   text=request.get('text','')
   if not isinstance(text,str) or len(text)>1000:raise ValueError('Podaj tekst do 1000 znaków.')
   return {'words':explain(text),'vocabulary':stats(),'scope':'Rozpoznanie pojęć; nie potwierdza rozumienia całego zadania.'}
  if request.get('action')=='teach':
   if request.get('concept') not in ('bottom','top'):raise ValueError('Nowe nazwy można przypisać do dna albo pokrywki.')
   forms=request.get('forms')
   if not isinstance(forms,list) or len(forms)>30:raise ValueError('Podaj najwyżej 30 form słowa.')
   return teach(request['concept'],forms,'Jawna lekcja użytkownika w lokalnym dashboardzie.')
  return stats()

def foundations(request):
 from geometry_foundations import run
 with lock:return run(request)

def academic(request):
 if os.environ.get('TSI_INLINE_MATH')=='1':
  from academic import run
  return run(request)
 timeout=max(15,min(120,int(os.environ.get("TSI_WORKER_TIMEOUT","15"))))
 if request.get("task")=="relations" and request.get("model")=="student":timeout=max(timeout,60)
 worker="import json,sys;from academic import run;\ntry: print(json.dumps(run(json.load(sys.stdin)),ensure_ascii=True))\nexcept (ValueError,TypeError,SyntaxError,KeyError) as e: print(json.dumps({'error':str(e)}))"
 try:
  completed=subprocess.run([sys.executable,'-B','-c',worker],cwd=ROOT/'code/manager',input=json.dumps(request),capture_output=True,text=True,encoding='utf-8',timeout=timeout,check=True)
 except subprocess.TimeoutExpired:raise ValueError(f'Przekroczono limit {timeout} sekund. Uprość zadanie.')
 result=json.loads(completed.stdout)
 if 'error' in result:raise ValueError(result['error'])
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

class LocalServer(ThreadingHTTPServer):
 allow_reuse_address=False
 def server_bind(self):
  if hasattr(socket,'SO_EXCLUSIVEADDRUSE'):self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
  super().server_bind()


_budget_core=None
def budget(request):
 global _budget_core
 from datetime import date
 if not isinstance(request,dict) or not isinstance(request.get('context'),dict):raise ValueError('Budget requires an explicit data snapshot')
 context=request['context']
 if not context.get('records'):return {'status':'needs_data','missing':['records']}
 config=json.loads((ROOT/'tsi_modules.json').read_text(encoding='utf-8'))
 muz=(ROOT/config['muz_root']).resolve()
 if str(muz) not in sys.path:sys.path.append(str(muz))
 if _budget_core is None:
  from tsi_shared.adapters import create_core
  _budget_core=create_core()
 return _budget_core.run({'schema':'tsi.task_matrix/1','goal':'muz.budget','slots':{'context':context,'today':date.today().isoformat(),'profile':request.get('profile',{}),'command':request.get('command','Przygotuj plan budżetu')},'sources':['muz-dashboard-records'],'interpretation':'explicit'})

def text(request):
 if not isinstance(request.get('text'),str) or not 1<=len(request['text'].strip())<=1500:raise ValueError('Podaj tekst o długości 1–1500 znaków.')
 if request.get('language','pl') not in ('pl','en'):raise ValueError('Nieobsługiwany język.')
 from native_reader import read
 result=read({'description':request['text'],'task_context':request.get('context'),'response_language':request.get('language','pl')})
 if result is None:return {'status':'needs_clarification','answer':'Doprecyzuj cel i dane zadania.' if request.get('language','pl')=='pl' else 'Please specify the task and its data.','verified':False}
 return result
