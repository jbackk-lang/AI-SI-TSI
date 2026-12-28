from pathlib import Path
import sys,json,tempfile
import torch
torch.set_num_threads(1)
W=Path(__file__).resolve().parent
R=Path('C:/Users/jback/Downloads/a/TSI-math-validator-5/code/tsi_core')
sys.path.insert(0,str(R))
from system import TSISystem

def packet(goal,slots):return {'schema':'tsi.task_matrix/1','goal':goal,'sources':['internal-synthetic-v1'],'interpretation':'explicit','slots':slots}
q={'entity':'x','relation':'has_exact_value','value':{'$step':'calculate.result.values.x.exact'},'scope':'verified-calculation'}
plan={'schema':'tsi.workflow/1','goal':'Calculate an exact value and register its verified evidence','steps':[
 {'id':'calculate','verify':'linear_exact','effect':'read_only','request':packet('math.linear',{
  'variables':[{'id':'x','unit':'1'}], 'relations':[{'coefficients':{'x':7},'rhs':2,'unit':'1','source':'given'}]})},
 {'id':'evidence','verify':'source_evidence','effect':'read_only','request':packet('evidence.check',{
  'query':q,'facts':[{**q,'positive':True,'source':'verified-calculate-step'}]})}]}
with tempfile.TemporaryDirectory(prefix='tsi-internal-workflow-') as temporary:
 first=TSISystem();before=first.reply([['A',0],['B',1]],'Oblicz A i B.')
 paused=first.workflow_reply('internal',plan,{'source_revision':'synthetic-v1'},max_steps=1,state_directory=temporary)
 assert paused['status']=='paused' and paused['executions']==1
 second=TSISystem()
 resumed=second.workflow_reply('internal',plan,{'source_revision':'synthetic-v1'},state_directory=temporary)
 assert resumed['status']=='completed' and resumed['executions']==2
 assert resumed['records']['calculate']['response']['result']['values']['x']['exact']=='2/7'
 assert resumed['records']['evidence']['response']['result']['model_id']=='TSI-SHARED-EVIDENCE-bc8e21c9'
 assert second.reply([['A',0],['B',1]],'Oblicz A i B.')==before
 report={'internal_workflow':'passed','pause_and_new_instance_resume':'passed','prior_core_response_unchanged':True,
         'shared_model':resumed['records']['evidence']['response']['result']['model_id'],
         'native_model':resumed['native_core_model_id'],'executions':resumed['executions']}
 (W/'internal-workflow-report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
 print(json.dumps(report))
