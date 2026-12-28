"""One bounded request to the current shared TSI engine."""
import sys,json,os,hashlib
from pathlib import Path

def run(engine,request):
 root=Path(engine);core=root/'code/tsi_core';manager=root/'code/manager'
 os.environ.update(OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
 if request['operation']=='scientific':
  sys.path.insert(0,str(Path(__file__).parent/'modules'))
  from tsi_scientific import work
  result=work(request['command']);result['status']='calculated';return result
 if request['operation']=='context_propagate':
  from context_causal import propagate
  return propagate(root,request['matrix'])
 if request['operation']=='vector_links':
  from vector_language import worker
  return worker(root,Path(__file__).parent,request['frames'],request.get('conflicted',False))
 if request['operation']=='core':
  sys.path.insert(0,str(core));os.chdir(core)
  import torch
  torch.set_num_threads(1)
  from system import TSISystem
  system=TSISystem();result=system.reply(request['facts'],request['text'],language=request.get('language','pl'))
  result.update(model_id=system.active_configuration['model_id'],engine='TSI native',status='core_result');return result
 sys.path.insert(0,str(manager));os.chdir(root)
 if request['operation']=='story':
  sys.path.insert(0,str(root));import dashboard_server
  return dashboard_server.story({'description':request['text'],'language_bridge':True})
 if request['operation']=='academic':
  from academic import run
  task=request['task']
  if task not in ('integral','matrix','logic','audit','relations'):raise ValueError('Nieobsługiwane narzędzie.')
  return run(request)
 if request['operation']=='calculation':
  from academic import expression,X
  import sympy as s
  text=request['text'].strip()
  for a,b in [('²','^2'),('³','^3'),('−','-'),('×','*'),('÷','/'),('π','pi')]:text=text.replace(a,b)
  if len(text)>180:raise ValueError('Wyrażenie może mieć do 180 znaków.')
  if '=' in text:
   if text.count('=')!=1:raise ValueError('Podaj jedno równanie.')
   from study_support import domain_of
   left,right=text.split('=');lhs=expression(left.strip());rhs=expression(right.strip());domain=s.Intersection(domain_of(left.strip(),{}),domain_of(right.strip(),{}))
   solutions=s.solveset(lhs-rhs,X,domain=domain)
   return dict(status='calculated',answer='x ∈ '+str(solutions),domain=str(domain),result=str(solutions))
  sys.path.insert(0,str(Path(__file__).parent/'modules'))
  from tsi_scientific import work
  result=work('evaluate '+text.replace('^','**').replace('Abs(','abs(').replace('E','e'));result['status']='calculated';return result
 raise ValueError('Nieznana operacja silnika.')

if __name__=='__main__':
 try:
  payload=json.load(sys.stdin);result=run(payload['engine'],payload['request']);print(json.dumps(result,ensure_ascii=True,allow_nan=False))
 except Exception as error:print(json.dumps({'error':str(error)},ensure_ascii=True));sys.exit(1)
