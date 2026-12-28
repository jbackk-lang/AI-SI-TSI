import json,math
from pathlib import Path
import sympy as s
def compute(path,r):
 if path=='/api/validate':
  from input_validation import validate,InputError
  try:return validate(r)
  except InputError as error:return {'valid':False,'diagnostic':error.diagnostic}
 if path=='/api/academic':
  from academic import run
  return run(r)
 if path=='/api/equation-analysis':
  from equation_analysis import analyze
  return analyze(r)
 if path=='/api/triangle':
  from triangle_course import run
  return run(r)
 if path=='/api/foundations':
  action=r.get('action','lesson')
  if action in ('geometry_teacher','geometry_teacher_schema','geometry_steps'):
   from geometry_teacher import run
   return run(r)
  if action=='physics':
   from physics_teacher import run
   return run(r)
  if action in ('geometry_measure','geometry_named'):
   from geometry_measurements import run
   return run(r)
  if action=='verify':
   from geometry_foundations import verify
   return verify(r)
  if action=='relation':
   from geometry_foundations import verify
   q=dict(r);q['task']='line_relation' if r.get('task')!='angle' else 'angle'
   result=verify(q);return dict(result,status='verified',predicted=result['result'],teacher=result['result'],scope='Dokładne obliczenie geometryczne / Exact geometry')
  if action=='figure_schema':
   from figure_geometry import schema
   return schema()|{'reports':{},'meanings':{}}
  if action=='figure_parts':
   from figure_geometry import triangle_parts
   return triangle_parts(r.get('points'),r.get('base',0))
  if action=='figure_implication':
   from figure_geometry import implication
   return implication(r.get('source'),r.get('target'))
  if action=='figure_classify':
   from figure_geometry import geometry
   result=geometry(r.get('points'));return {k:v for k,v in result.items() if k!='points'}
  if action in ('trigonometry','trig_schema','trig_describe'):
   from trigonometry import run
   return run(r)
  if action=='lesson':
   from geometry_foundations import CONCEPTS
   return dict(concepts=CONCEPTS,results=dict(dev_correct=0,dev_n=0,reserved_correct=0,reserved_n=0,baseline_dev=0),stages=[],scope='Demo bez sieci TSI',neural_training=False)
  if action in ('relation_report','learning_status','memory_status'):return {'enabled':False,'demo':True}
  raise ValueError('Ta funkcja wymaga pełnej wersji TSI / This feature requires the full TSI version.')
 if path=='/api/run':
  from workspace_analysis import run
  from equation_analysis import analyze
  data=dict(r)
  if not data.get('instruction'):data['instruction']='Rozwiąż równanie i narysuj wykres'
  result=run(data,analyze)
  if result is None:raise ValueError('Wybierz rozwiązanie równania, wykres albo rozwiązanie z wykresem. / Choose equation solving, plotting, or both.')
  return result
 raise ValueError('Funkcja niedostępna w demo / Feature unavailable in demo.')
