from pathlib import Path
import json,sys,os,contextlib
ROOT=Path(__file__).resolve().parent;sys.path.insert(0,str(ROOT))
os.environ['TSI_INLINE_READER']='1';os.environ['TSI_INLINE_MATH']='1'
def dispatch(request):
 import backend
 operations={name:getattr(backend,name) for name in ('solve','story','academic','foundations','equation_study','equation_import','quantum_linear','language_bridge','vocabulary','budget','text')}
 if request.get('schema')!='tsi.math/1' or request.get('operation') not in operations or not isinstance(request.get('params'),dict):raise ValueError('Invalid mathematical task contract')
 return operations[request['operation']](request['params'])
def response(request):
 try:
  with contextlib.redirect_stdout(sys.stderr):result=dispatch(request)
  return {'schema':'tsi.math/1','result':result}
 except Exception as error:return {'schema':'tsi.math/1','error':str(error),'error_type':type(error).__name__}
if '--serve' in sys.argv:
 for line in sys.stdin:
  try:reply=response(json.loads(line))
  except Exception as error:reply={'schema':'tsi.math/1','error':str(error)}
  print(json.dumps(reply,ensure_ascii=True),flush=True)
else:print(json.dumps(response(json.load(sys.stdin)),ensure_ascii=True),flush=True)
