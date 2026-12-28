"""Standard Lightning engine for the existing TSI objective and latest lineage."""
import argparse,json,random,sys,time,shutil
from pathlib import Path
ROOT=Path(__file__).parent
sys.path.insert(0,str(ROOT/'lightning_runtime'))
import torch
import pytorch_lightning as L
from torch.utils.data import DataLoader
from pytorch_lightning.callbacks import ModelCheckpoint
from pytorch_lightning.loggers import CSVLogger
from context_span_reader_20261101 import load_student,assess,read_source
from context_training_objective_20261101 import training_loss
from field_relation_curriculum_20261101 import relation_pairs
from source_context_curriculum_20261101 import assessment_cases
from tsi_rebuild_20261028.optimizer_state import restore_optimizer
from tsi_rebuild_20261028.snapshots import SnapshotQueue,_json
from tsi_rebuild_20261028.learning_head import head_run,advance
from tsi_rebuild_20261028.train import dataset,assess as assess_copy
from tsi_rebuild_20261028.train_fields import assess as assess_fields
from tsi_rebuild_20261028.fields import random_rows
from tsi_rebuild_20261028.train_plan import lesson,assess as assess_plan
from mandatory_logic_runtime import MandatoryLogic

class TSITraining(L.LightningModule):
 def __init__(self,parent):
  super().__init__();self.parent=parent;self.model=load_student(parent)
  self.rng=random.Random();self.rng.setstate(parent['python_rng'])
  self.restore_rng={'torch':parent['torch_rng'],'python':parent['python_rng'],'cuda':parent.get('cuda_rng',[])}
  self.data=dataset();self.losses=[];self.durations=[];self.step_started=None;self.report_root=None;self.last_checkpoint_rng=None
 def configure_optimizers(self):return restore_optimizer(self.model,self.parent['optimizer'])
 def on_train_start(self):
  self.train()
  self.rng.setstate(self.restore_rng['python']);torch.set_rng_state(self.restore_rng['torch'])
  if torch.cuda.is_available() and self.restore_rng.get('cuda'):torch.cuda.set_rng_state_all(self.restore_rng['cuda'])
 def training_step(self,batch,batch_idx):
  if not self.model.training:raise RuntimeError('TSI must be in training mode during optimization')
  self.step_started=time.perf_counter()
  rows=relation_pairs(self.rng,12)
  loss=training_loss(self.model,rows,self.rng,self.data)
  self.losses.append(float(loss.detach()))
  self.log('train_loss',loss,on_step=True,on_epoch=False,batch_size=12)
  return loss
 def on_train_batch_end(self,outputs,batch,batch_idx):
  self.durations.append(time.perf_counter()-self.step_started)
  if self.report_root is not None and self.global_step%5==0:
   report=dict(state='training',engine='pytorch_lightning',updates=self.global_step,
      absolute_step=self.parent['step']+self.global_step,loss=self.losses[-1],step_seconds=self.durations[-1])
   _json(self.report_root/'status.json',report);print(json.dumps(report),flush=True)
 def on_save_checkpoint(self,checkpoint):
  checkpoint['tsi_rng']={'torch':torch.get_rng_state(),'python':self.rng.getstate(),
      'cuda':torch.cuda.get_rng_state_all() if torch.cuda.is_available() else []}
  checkpoint['tsi_parent_step']=self.parent['step']
  self.last_checkpoint_rng=checkpoint['tsi_rng']
 def on_load_checkpoint(self,checkpoint):self.restore_rng=checkpoint['tsi_rng']

def trainer(root,steps,checkpoint=True):
 return L.Trainer(accelerator='auto',devices=1,max_steps=steps,max_epochs=-1,
  logger=CSVLogger(str(root),name='metrics') if checkpoint else False,
  callbacks=[ModelCheckpoint(dirpath=root/'checkpoints',save_last=True,save_top_k=0,every_n_train_steps=5)] if checkpoint else [],
  enable_checkpointing=checkpoint,enable_progress_bar=False,enable_model_summary=False,
  gradient_clip_val=1.,gradient_clip_algorithm='norm',log_every_n_steps=1,num_sanity_val_steps=0)

def loader(steps):
 # Isolated loader generator prevents iterator initialization consuming model RNG.
 return DataLoader(range(steps),batch_size=None,num_workers=0,generator=torch.Generator().manual_seed(7301))

def evaluate(model):
 # Evaluators may construct fixed reference modules. Their initialization must
 # not consume the training RNG stream, even when no gradient is calculated.
 with torch.random.fork_rng(devices=list(range(torch.cuda.device_count()))):
  return _evaluate(model)

def _evaluate(model):
 from context_transfer_check_20261101 import check
 model.eval();rng=random.Random(81129);prng=random.Random(8129)
 fields=random_rows(rng,24)
 plans=[lesson(random.Random(8129+i),True,i%2==1) for i in range(4)]
 return dict(context=assess(model,assessment_cases()),transfer=check(model),retained=dict(
  copy=assess_copy(model,dataset()['test']),fields=assess_fields(model,fields),
  plan=assess_plan(model,plans,0),logic_verified=MandatoryLogic().verify()))

def real_source(model):
 page=json.loads((ROOT.parent/'tsi-procedure-routing-20261101/live-network-result.json').read_text(encoding='utf-8'))
 lines=page['answer'].splitlines()
 prep=next(x for x in lines if x.startswith('Czas przygotowania:'));cook=next(x for x in lines if x.startswith('Czas gotowania'))
 cases=[('Ile trwa przygotowanie?',prep,'20 minut'),('Ile trwa gotowanie?',cook,'1 godzina 30 minut'),('Ile trwa gotowanie?',prep,None),('Ile trwa przygotowanie?',cook,None)]
 results=[]
 for question,context,expected in cases:
  out=read_source(model,question,context)
  exact=out['status']=='not_found' if expected is None else out['status']=='read' and out['text']==expected
  results.append(dict(question=question,context=context,expected=expected,result=out,exact=exact))
 return dict(exact=sum(x['exact'] for x in results),total=4,outputs=results,expected_answers_sent_to_inference=False)

def export(module,engine,parent_run,root):
 state=module.model.state_dict();parent=module.parent
 rng=module.last_checkpoint_rng
 if rng is None:raise RuntimeError('A standard checkpoint must exist before native export')
 payload={**parent,'weights':{k:v for k,v in state.items() if not k.startswith('context_reader.')},
  'context_reader_weights':{k:v for k,v in state.items() if k.startswith('context_reader.')},
  'optimizer':engine.optimizers[0].state_dict(),'python_rng':rng['python'],
  'torch_rng':rng['torch'],'cuda_rng':rng['cuda'],
  'step':parent['step']+engine.global_step,'stage_parent':parent_run,'training_engine':'pytorch_lightning '+L.__version__}
 SnapshotQueue(root/'snapshots').save(payload,payload['step'])
 return payload

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--steps',type=int,default=20)
 parser.add_argument('--resume',action='store_true')
 parser.add_argument('--parity',action='store_true');args=parser.parse_args()
 torch.set_num_threads(2);base=ROOT/'tsi_rebuild_20261028/runs';parent_run=head_run()
 parent=SnapshotQueue(base/parent_run/'snapshots').load()
 if args.parity:
  root=ROOT/'lightning-parity-20261101';root.mkdir(exist_ok=True)
  # The exact same objective, RNG, weights and Adam moments, one update each.
  manual=load_student(parent);optimizer=restore_optimizer(manual,parent['optimizer'])
  rng=random.Random();rng.setstate(parent['python_rng']);torch.set_rng_state(parent['torch_rng'])
  manual.train();start=time.perf_counter();optimizer.zero_grad(set_to_none=True)
  loss=training_loss(manual,relation_pairs(rng,12),rng,dataset());loss.backward()
  torch.nn.utils.clip_grad_norm_(manual.parameters(),1.,error_if_nonfinite=True);optimizer.step()
  manual_seconds=time.perf_counter()-start;manual_torch_rng=torch.get_rng_state()
  module=TSITraining(parent);engine=trainer(root,1,False);engine.fit(module,train_dataloaders=loader(1))
  diffs={name:float((v-module.model.state_dict()[name]).abs().max()) for name,v in manual.state_dict().items()}
  result=dict(loss_manual=float(loss.detach()),loss_lightning=module.losses[0],
   maximum_parameter_difference=max(diffs.values()),manual_seconds=manual_seconds,
   lightning_step_seconds=module.durations[0],python_rng_equal=rng.getstate()==module.rng.getstate(),
   torch_rng_equal=torch.equal(torch.get_rng_state(),manual_torch_rng),
   version=L.__version__,lineage_advanced=False)
  _json(root/'parity.json',result);print(json.dumps(result),flush=True)
  if result['maximum_parameter_difference']>1e-6 or not result['python_rng_equal'] or not result['torch_rng_equal']:raise RuntimeError('Engine parity failed')
  return
 run='context-lightning-8m-20261101-1';root=base/run
 resume_state=None
 if args.resume:
  origin=json.loads((root/'origin.json').read_text(encoding='utf-8'));parent_run=origin['parent_run']
  if head_run() not in (run,parent_run):raise RuntimeError('Refusing to resume an older lineage')
  parent=SnapshotQueue(base/parent_run/'snapshots').load()
  old=torch.load(root/'checkpoints/final.ckpt',map_location='cpu',weights_only=False)
  shutil.copyfile(root/'checkpoints/final.ckpt',root/f'checkpoint-before-resume-step-{old["global_step"]}.ckpt')
  resume_state=old['state_dict']
  del old
 else:
  root.mkdir();_json(root/'origin.json',dict(parent_run=parent_run,step=parent['step']))
 _json(root/'status.json',dict(state='starting',parent_run=parent_run))
 try:
  module=TSITraining(parent);module.report_root=root
  if resume_state is not None:module.load_state_dict(resume_state,strict=True)
  before=evaluate(module.model);_json(root/('baseline-resume.json' if args.resume else 'baseline.json'),before)
  module.train()
  engine=trainer(root,args.steps)
  engine.fit(module,train_dataloaders=loader(args.steps),ckpt_path=root/'checkpoints/final.ckpt' if args.resume else None)
  engine.save_checkpoint(root/'checkpoints/final.ckpt')
  result=evaluate(module.model);result['real_source']=real_source(module.model)
  result['regressions']=[name for name in ('context','transfer') if result[name]['exact']<before[name]['exact']]
  result['regressions'] += ['retained_'+name for name in ('copy','fields','plan') if result['retained'][name]['exact']<before['retained'][name]['exact']]
  if not result['retained']['logic_verified']:result['regressions'].append('logic_rules')
  result['qualified_for_deployment']=False
  result['timing']=dict(total_steps=engine.global_step,measured_steps=len(module.durations),seconds=module.durations,mean_seconds=sum(module.durations)/len(module.durations))
  if (root/'assessment.json').exists():
   previous=json.loads((root/'assessment.json').read_text(encoding='utf-8'))
   _json(root/f'assessment-before-resume-{parent["step"]+engine.global_step}.json',previous)
  _json(root/'assessment.json',result)
  payload=export(module,engine,parent_run,root);advance(run,parent_run)
  _json(root/'status.json',dict(state='finished',step=payload['step'],context=result['context']['exact'],real_source=result['real_source']['exact']))
  print(json.dumps(dict(event='finished',exact=result['context']['exact'],real_source=result['real_source']['exact'],timing=result['timing'])),flush=True)
 except BaseException as exc:
  _json(root/'status.json',dict(state='failed',error=repr(exc)));raise

if __name__=='__main__':main()
