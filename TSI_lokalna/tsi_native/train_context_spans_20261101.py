"""One joint continuation: learned source spans + presence + core rehearsals."""
import json,os,random,time,sys
from pathlib import Path
import torch
from torch.nn import functional as F
from context_span_reader_20261101 import load_student,pack_context,assess
from source_context_curriculum_20261101 import rows,paired_rows,assessment_cases
from tsi_rebuild_20261028.snapshots import SnapshotQueue,_json
from tsi_rebuild_20261028.learning_head import head_run,advance
from tsi_rebuild_20261028.optimizer_state import restore_optimizer
from tsi_rebuild_20261028.train import dataset,pack as pack_copy,assess as assess_copy
from tsi_rebuild_20261028.fields import random_rows,pack as pack_fields
from tsi_rebuild_20261028.train_fields import assess as assess_fields
from tsi_rebuild_20261028.train_plan import lesson,assess as assess_plan
from tsi_rebuild_20261028.plan_decoder import prepare,pack as pack_plan
from tsi_rebuild_20261028.core import encode,EOS
from mandatory_logic_runtime import MandatoryLogic

ROOT=Path(__file__).parent;BASE=ROOT/'tsi_rebuild_20261028/runs';RUN='context-span-heads-8m-20261101-1'
PAIRED='--paired' in sys.argv
if PAIRED:RUN='context-span-paired-8m-20261101-1'
LEXICAL='--lexical-matrix' in sys.argv
if LEXICAL:RUN='context-lexical-matrix-8m-20261101-1'
RELATIONS='--field-relations' in sys.argv
if RELATIONS:RUN='context-field-relations-8m-20261101-1'
RESUME='--resume' in sys.argv
def main():
 root=BASE/RUN;root.mkdir(exist_ok=RESUME);lock=root/'training.lock';lock.write_text(str(os.getpid()))
 try:train(root)
 except BaseException as exc:_json(root/'status.json',dict(state='failed',pid=None,error=repr(exc)));raise
 finally:lock.unlink(missing_ok=True)

def train(root):
 torch.set_num_threads(2);device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
 lineage_head=head_run();parent_run=lineage_head
 parent=SnapshotQueue((root if RESUME else BASE/parent_run)/'snapshots').load()
 if RESUME:
  parent_run=parent['stage_parent']
  if lineage_head not in (RUN,parent_run):raise RuntimeError('Refusing to resume an older lineage')
 torch.set_rng_state(parent['torch_rng']);model=load_student(parent,device,upgrade_lexical=LEXICAL,upgrade_relations=RELATIONS)
 optimizer=restore_optimizer(model,parent['optimizer'])
 if RELATIONS:
  parameter=model.context_reader['lexical'].weight
  for key in ('exp_avg','exp_avg_sq','max_exp_avg_sq'):
   old=optimizer.state[parameter].get(key)
   if old is not None and old.shape!=parameter.shape:
    expanded=torch.zeros_like(parameter);expanded[:,:old.shape[1]]=old
    optimizer.state[parameter][key]=expanded
 for g in optimizer.param_groups:g['lr']=.001 if all(n.startswith('context_reader.') for n in g['parameter_names']) else .00006 if PAIRED else .00003
 rng=random.Random();rng.setstate(parent['python_rng']);torch.set_rng_state(parent['torch_rng'])
 if device.type=='cuda' and parent.get('cuda_rng'):torch.cuda.set_rng_state_all(parent['cuda_rng'])
 logic=MandatoryLogic();queue=SnapshotQueue(root/'snapshots');data=dataset();validation=assessment_cases()
 fields=random_rows(random.Random(81129),24);plans=[lesson(random.Random(8129+i),True,i%2==1) for i in range(4)]
 started=time.monotonic();completed=0
 def retained():
  model.eval();return dict(copy=assess_copy(model,data['test']),fields=assess_fields(model,fields),plan=assess_plan(model,plans,0),logic_verified=logic.verify())
 def save():
  state=model.state_dict()
  queue.save({**parent,'format':'tsi-context-span/1','config':model.config,
      'weights':{k:v for k,v in state.items() if not k.startswith('context_reader.')},
      'context_reader_weights':{k:v for k,v in state.items() if k.startswith('context_reader.')},
      'reader_variant':'lexical_matrix' if model.lexical_matrix else 'span_heads',
      'inference_factory':'context_span_reader_20261101.load_student','optimizer':optimizer.state_dict(),
      'step':parent['step']+completed,'python_rng':rng.getstate(),'torch_rng':torch.get_rng_state(),
      'cuda_rng':torch.cuda.get_rng_state_all() if device.type=='cuda' else [],'stage_parent':parent_run},parent['step']+completed)
 _json(root/'status.json',dict(state='baseline',pid=os.getpid(),device=str(device)))
 before=dict(context=assess(model,validation),retained=retained())
 _json(root/(f"baseline-resume-{parent['step']}.json" if RESUME else 'baseline.json'),before);save()
 retention_reference=json.loads((root/'baseline.json').read_text(encoding='utf-8'))['retained']
 print(json.dumps(dict(event='baseline',exact=before['context']['exact'],total=48)),flush=True)
 for step in range(1,81 if LEXICAL else 201):
  if (root/'STOP').exists() or time.monotonic()-started>(600 if LEXICAL else 900):break
  if RELATIONS:
   from field_relation_curriculum_20261101 import relation_pairs
   batch=relation_pairs(rng,12)
  else:batch=(paired_rows if PAIRED else rows)(rng,12)
  model.train();optimizer.zero_grad(set_to_none=True)
  from context_training_objective_20261101 import training_loss
  loss=training_loss(model,batch,rng,data,paired=PAIRED)
  loss.backward()
  if step==1:
   gradients={prefix:sum(float(p.grad.norm()) for n,p in model.named_parameters() if n.startswith(prefix) and p.grad is not None) for prefix in ('encoder.','decoder.','timdr.','context_reader.','plan_')}
   _json(root/'gradients.json',gradients)
   if not all(gradients.values()):raise RuntimeError('Incomplete joint gradient: '+str(gradients))
  torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True);optimizer.step();completed=step
  with (root/'lessons.jsonl').open('a',encoding='utf-8') as file:file.write(json.dumps(dict(step=step,rows=batch),ensure_ascii=False)+'\n')
  if step%20==0:
   result=assess(model,validation);ret=retained();save()
   event=dict(step=step,loss=float(loss.detach()),context=result['exact'],total=48,supported=result['supported'],missing=result['missing'],retained={k:v['exact'] for k,v in ret.items() if isinstance(v,dict)},seconds=round(time.monotonic()-started,2))
   _json(root/'sample.json',result);_json(root/'status.json',dict(state='training',pid=os.getpid(),**event));print(json.dumps(event),flush=True)
   _json(root/f'assessment-step-{parent["step"]+completed}.json',result)
   if any(ret[k]['exact']<retention_reference[k]['exact']-(1 if ret[k]['total']<=4 else 2) for k in ('copy','fields','plan')):break
 save();result=dict(context=assess(model,validation),retained=retained(),updates=completed,parent_run=parent_run)
 _json(root/'assessment.json',result);advance(RUN,parent_run)
 _json(root/'status.json',dict(state='finished',pid=None,step=parent['step']+completed,updates=completed))
 print(json.dumps(dict(event='finished',exact=result['context']['exact'],total=48,updates=completed)),flush=True)

if __name__=='__main__':main()
