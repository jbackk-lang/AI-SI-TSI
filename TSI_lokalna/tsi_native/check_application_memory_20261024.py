from pathlib import Path
import importlib.util,json,shutil,sys,time,uuid
W=Path(__file__).resolve().parent;S=W/'application-memory-20261024';checks=[]
for name,color in [('TSI-MUZ','niebieski'),('TSI-math-validator-5','czerwony')]:
 root=S/name
 shutil.copy2(Path('C:/Users/jback/Downloads/a')/name/'tsi_math_binding.py',root/'tsi_math_binding.py')
 (root/'tsi_math_service.json').write_text(json.dumps({'root':(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/integrated_math'))}),encoding='utf-8')
 sys.path.insert(0,str(root))
 spec=importlib.util.spec_from_file_location('tested_gateway_'+name.replace('-','_'),root/'application_tsi_gateway.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
 gateway=module.ApplicationTSI(root,'muz' if name=='TSI-MUZ' else 'math-validator')
 profile='test-'+uuid.uuid4().hex
 def run(operation,**data):return gateway.run({'operation':operation,**data},memory_profile=profile)['response']
 run('text',text=f'Ola ma {color} plecak.')
 run('new_conversation')
 reply=run('text',text='Jaki kolor ma plecak Oli?')
 assert color in reply['answer'],reply
 checks.append(name+': persistent recall')
 count=run('memory',params={'action':'status'})['capacity']['used_entries']
 assert count==1,count
 assert gateway.run({'operation':'memory','params':{'action':'status'}},memory_profile='foreign')['response']['capacity']['used_entries']==0
 checks.append(name+': profile isolation')
 gateway.dialogue.close()
 reply=run('text',text='Jaki kolor ma plecak Oli?')
 assert color in reply['answer'],reply
 checks.append(name+': worker restart persistence')
 answer=run('text',text='Dodaj 2 do 8')['answer'];assert '10' in answer,answer
 checks.append(name+': calculation')
 run('memory',params={'action':'enabled','enabled':False})
 assert run('memory',params={'action':'status'})['enabled'] is False
 run('memory',params={'action':'enabled','enabled':True})
 checks.append(name+': pause/resume')
 assert name not in gateway.status().get('persistent_memory','')
 gateway.dialogue.close();gateway.math_service.close()
 print(name+': 5/5',flush=True)
result={'correct':len(checks),'total':10,'checks':checks,'scope':'Staged gateways and actual TSI runtime; synthetic private profiles. Domain operations unchanged.'}
(S/'checks.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
