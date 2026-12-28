from pathlib import Path
import shutil,datetime,json
W=Path(__file__).resolve().parent;tsi=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));service=tsi/'integrated_math';muz=Path('C:/Users/jback/Downloads/a/TSI-MUZ');validator=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app')))
stamp=datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
for root,names in [(service,['backend.py','worker.py']),(muz,['application_tsi_gateway.py','tsi_modules.json']),(validator,['application_tsi_gateway.py'])]:
 backup=root/'backups'/('before-shared-tsi-'+stamp)
 for name in names:
  target=backup/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(root/name,target)
p=service/'backend.py';body=p.read_text(encoding='utf-8')
assert 'def budget(request):' not in body
body+='''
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
  _budget_core=create_core(context_loader=lambda snapshot:snapshot)
 return _budget_core.run({'schema':'tsi.task_matrix/1','goal':'muz.budget','slots':{'context':context,'today':date.today().isoformat(),'profile':request.get('profile',{}),'command':request.get('command','Przygotuj plan budżetu')},'sources':['muz-dashboard-records'],'interpretation':'explicit'})

def text(request):
 if not isinstance(request.get('text'),str) or not 1<=len(request['text'].strip())<=1500:raise ValueError('Podaj tekst o długości 1–1500 znaków.')
 if request.get('language','pl') not in ('pl','en'):raise ValueError('Nieobsługiwany język.')
 from native_reader import read
 result=read({'description':request['text'],'task_context':request.get('context'),'response_language':request.get('language','pl')})
 if result is None:return {'status':'needs_clarification','answer':'Doprecyzuj cel i dane zadania.' if request.get('language','pl')=='pl' else 'Please specify the task and its data.','verified':False}
 return result
'''
p.write_text(body,encoding='utf-8')
p=service/'worker.py';body=p.read_text(encoding='utf-8');old="'language_bridge','vocabulary')";assert old in body;body=body.replace(old,"'language_bridge','vocabulary','budget','text')");p.write_text(body,encoding='utf-8')
shutil.copy2(validator/'tsi_math_binding.py',muz/'tsi_math_binding.py')
(muz/'tsi_math_service.json').write_text(json.dumps({'schema':'tsi.math/1','root':'../AI-SI-TSI/TSI/integrated_math'},indent=2),encoding='utf-8')
for root in (muz,validator):
 p=root/'application_tsi_gateway.py';body=p.read_text(encoding='utf-8')
 if root==muz:
  old='self.core=None;self.academic_executor=academic_executor';assert old in body
  body=body.replace(old,"self.core=None;self.academic_executor=academic_executor;from tsi_math_binding import load;self.math_service=load(self.root)")
  old="result=self.core.run({'schema':'tsi.task_matrix/1','goal':'muz.budget','slots':{'context':context,'today':date.today().isoformat(),'profile':{},'command':request.get('command','Przygotuj plan budzetu')},'sources':['muz-dashboard-records'],'interpretation':'explicit'})"
  assert old in body;body=body.replace(old,"result=self.math_service.run('budget',{'context':context,'profile':request.get('profile',{}),'command':request.get('command','Przygotuj plan budzetu')})")
  body=body.replace("'dialogue_generator_deployed':False","'dialogue_generator_deployed':False,'mathematics_service':'TSI/integrated_math'")
 start=body.index('    from tsi_shared.tasks import TaskService\n');end=body.index("   elif operation=='budget'",start)
 body=body[:start]+"    result=self.math_service.run('text',{'text':text,'context':context,'language':request.get('language','pl')})\n"+body[end:]
 body=body.replace("'status':'prepared'","'status':'connected'")
 p.write_text(body,encoding='utf-8')
config=json.loads((muz/'tsi_modules.json').read_text(encoding='utf-8'));config['math_manager']='../AI-SI-TSI/TSI/integrated_math/code/manager';(muz/'tsi_modules.json').write_text(json.dumps(config,indent=2),encoding='utf-8')
print(json.dumps(dict(applications=['math-validator','muz'],shared_service=str(service),new_language_weights_deployed=False,backup_stamp=stamp)),flush=True)
