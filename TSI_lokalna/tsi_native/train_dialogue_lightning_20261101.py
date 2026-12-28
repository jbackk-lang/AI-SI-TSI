"""Joint response-generation learning plus retention of source reading, Lightning."""
import json,os,random,sys,time,re
from functools import lru_cache
from pathlib import Path
ROOT=Path(__file__).parent
sys.path.insert(0,str(ROOT/'lightning_runtime'))
import torch
from pytorch_lightning import Trainer,Callback
from pytorch_lightning.callbacks import ModelCheckpoint
from pytorch_lightning.loggers import CSVLogger
from train_lightning_tsi_20261101 import TSITraining,evaluate,loader,export
from dialogue_generator_20261101 import enlarge_context,loss as answer_loss,assess as assess_answers
from context_training_objective_20261101 import training_loss
from field_relation_curriculum_20261101 import relation_pairs
from tsi_rebuild_20261028.snapshots import SnapshotQueue,_json
from tsi_rebuild_20261028.learning_head import head_run,advance

CONDITIONING='--conditioning' in sys.argv
FULL_EPOCH='--full-epoch' in sys.argv
SHARED_INPUT='--shared-input' in sys.argv or FULL_EPOCH
RUN='dialogue-lightning-pl-8m-20261101-5' if FULL_EPOCH else 'dialogue-lightning-pl-8m-20261101-4' if SHARED_INPUT else 'dialogue-lightning-pl-8m-20261101-3' if CONDITIONING else 'dialogue-lightning-pl-8m-20261101-2'
@lru_cache(maxsize=1)
def grammar_dictionary():
 from tsi_rebuild_20261028.dictionary_read import dictionary
 return dictionary()

@lru_cache(maxsize=4096)
def is_verb(word):
 return any(entry.get('pos')=='verb' for entry in grammar_dictionary().lookup(word.casefold()))

def complete_response(row):
 words=re.findall(r'[^\W\d_]+',row['answer'])
 return len(words)>=5 and re.search(r'[.!?][\"”\']?$',row['answer'].strip()) and any(is_verb(word) for word in words)

class DialogueTraining(TSITraining):
 def __init__(self,parent,data):
  super().__init__(parent);self.dialogues=data
  self.short_dialogues=[r for r in data['train'] if len(r['source'].encode())<=256 and len(r['answer'].encode())<=96]
  self.sentence_stages={limit:[r for r in data['train'] if len(r['answer'].encode())<=limit and complete_response(r)] for limit in (160,256,384)}
  self.epoch_dialogues=self.sentence_stages[160] if FULL_EPOCH else self.short_dialogues
  self.lesson_order=None;self.lesson_cursor=0;self.hint_examples_seen=0
 def real_examples(self):
  if not FULL_EPOCH:return self.rng.sample(self.short_dialogues,2)
  if self.lesson_order is None:
   self.lesson_order=list(range(len(self.epoch_dialogues)));self.rng.shuffle(self.lesson_order)
  indices=self.lesson_order[self.lesson_cursor:self.lesson_cursor+2]
  if not indices:raise RuntimeError('Complete epoch already consumed; inspect before starting another')
  self.lesson_cursor+=len(indices)
  return [self.epoch_dialogues[i] for i in indices]
 def on_save_checkpoint(self,checkpoint):
  super().on_save_checkpoint(checkpoint)
  if FULL_EPOCH:
   curriculum=dict(order=self.lesson_order,cursor=self.lesson_cursor,total=len(self.epoch_dialogues),hint_examples_seen=self.hint_examples_seen,stage='complete_responses_up_to_160_bytes')
   checkpoint['tsi_dialogue_curriculum']=curriculum
   self.parent['dialogue_curriculum']=curriculum
 def on_load_checkpoint(self,checkpoint):
  super().on_load_checkpoint(checkpoint)
  if FULL_EPOCH:
   state=checkpoint['tsi_dialogue_curriculum'];self.lesson_order=state['order'];self.lesson_cursor=state['cursor'];self.hint_examples_seen=state.get('hint_examples_seen',0)
 def on_train_batch_end(self,outputs,batch,batch_idx):
  super().on_train_batch_end(outputs,batch,batch_idx)
  if self.report_root is not None and (self.report_root/'STOP').exists():self.trainer.should_stop=True
  if FULL_EPOCH and self.global_step%5==0:
   report=dict(state='training',engine='pytorch_lightning',updates=self.global_step,
    absolute_step=self.parent['step']+self.global_step,real_examples_seen=self.lesson_cursor,
    epoch_examples=len(self.epoch_dialogues),hint_examples_seen=self.hint_examples_seen,loss=self.losses[-1])
   _json(self.report_root/'status.json',report);print(json.dumps(report),flush=True)
 def configure_optimizers(self):
  optimizer=super().configure_optimizers();groups=[]
  for group in optimizer.param_groups:
   selections={}
   for name,param in zip(group['parameter_names'],group['params']):
    rate=.001 if name.startswith('dialogue_output.') else .00003 if name.startswith(('decoder.','context_reader.')) else .00001
    selections.setdefault(rate,[]).append((name,param))
   for rate,entries in selections.items():
    groups.append({**group,'lr':rate,'params':[p for n,p in entries],'parameter_names':[n for n,p in entries]})
  optimizer.param_groups=groups
  return optimizer
 def training_step(self,batch,batch_idx):
  if not self.model.training:raise RuntimeError('Dialogue optimization requires training mode')
  self.step_started=time.perf_counter()
  # Complete answers, sampled only from the training partition.
  if CONDITIONING:
   from conditional_dialogue_learning_20261101 import grounded_pairs,loss as conditional_loss
   real=self.real_examples()
   examples=grounded_pairs(self.rng,full_sentence=FULL_EPOCH,rich_context=FULL_EPOCH)+real
   if FULL_EPOCH:
    progress=self.lesson_cursor/len(self.epoch_dialogues)
    probability=max(0.,1.-progress/.8)
    hints=[repeat_hint(r) for r in real if self.rng.random()<probability]
    examples+=hints;self.hint_examples_seen+=len(hints)
    with (self.report_root/'lessons.jsonl').open('a',encoding='utf-8') as f:
     f.write(json.dumps(dict(update=self.global_step+1,real_cursor=self.lesson_cursor,examples=examples),ensure_ascii=False)+'\n')
   generation,diagnostics=conditional_loss(self.model,examples)
   self.log_dict({'paired_correct_nll':diagnostics['correct'],'paired_wrong_nll':diagnostics['mismatched']},on_step=True,on_epoch=False,batch_size=4)
  else:
   examples=self.rng.sample(self.dialogues['train'],2)
   generation=answer_loss(self.model,examples)
  replay=training_loss(self.model,relation_pairs(self.rng,4),self.rng,self.data)
  loss=generation+2.*replay
  self.losses.append(float(loss.detach()))
  self.log_dict({'train_loss':loss,'answer_token_loss':generation,'rehearsal_loss':replay},on_step=True,on_epoch=False,batch_size=2)
  return loss
 def on_after_backward(self):
  if self.global_step==0:
   gradients={prefix:sum(float(p.grad.norm()) for n,p in self.model.named_parameters() if n.startswith(prefix) and p.grad is not None) for prefix in ('embedding.','encoder.','decoder.','timdr.','dialogue_output.','context_reader.')}
   _json(self.report_root/'gradients.json',gradients)
   if not all(gradients.values()):raise RuntimeError('Incomplete joint dialogue gradient')

class QualityCheck(Callback):
 def __init__(self,root,baseline):self.root=root;self.baseline=baseline
 def on_train_batch_end(self,trainer,module,outputs,batch,batch_idx):
  if trainer.global_step%(20 if FULL_EPOCH else 10):return
  result=evaluate(module.model)
  response=assess_answers(module.model,module.dialogues['validation'][:3])
  if CONDITIONING:
   from conditional_dialogue_learning_20261101 import held_grounded
   _json(self.root/f'grounded-answers-step-{trainer.global_step}.json',assess_answers(module.model,held_grounded(full_sentence=FULL_EPOCH,rich_context=FULL_EPOCH)))
  if FULL_EPOCH:
   repeat=assess_answers(module.model,[repeat_hint(module.dialogues['validation'][0])])
   repeat.update(hint_supplied=True,references_sent_to_generation=True,scope='repetition with explicit teacher text; not an unassisted answer')
   _json(self.root/f'teacher-repeat-step-{trainer.global_step}.json',repeat)
  _json(self.root/f'answers-step-{trainer.global_step}.json',response)
  regressions=[name for name in ('context','transfer') if result[name]['exact']<self.baseline[name]['exact']-2]
  regressions += ['retained_'+name for name in ('copy','fields','plan') if result['retained'][name]['exact']<self.baseline['retained'][name]['exact']-1]
  if not result['retained']['logic_verified']:regressions.append('logic_rules')
  _json(self.root/f'check-step-{trainer.global_step}.json',dict(reading=result,answers=response,regressions=regressions))
  print(json.dumps(dict(event='dialogue_check',step=trainer.global_step,context=result['context']['exact'],transfer=result['transfer']['exact'],answer_token_loss=response['reference_token_loss'],regressions=regressions)),flush=True)
  module.train()
  if regressions:trainer.should_stop=True

def repeat_hint(row):
 return dict(source='U: Powtórz dokładnie pełną odpowiedź:\n'+row['answer']+'\nA:',answer=row['answer'])

def main():
 torch.set_num_threads(2)
 base=ROOT/'tsi_rebuild_20261028/runs';parent_run=head_run()
 root=base/RUN;resume_path=None;resume_state=None
 expected_parent='dialogue-lightning-pl-8m-20261101-4' if FULL_EPOCH else 'dialogue-lightning-pl-8m-20261101-3' if SHARED_INPUT else 'dialogue-lightning-pl-8m-20261101-2' if CONDITIONING else 'dialogue-lightning-pl-8m-20261101-1'
 if '--resume' in sys.argv:
  origin=json.loads((root/'origin.json').read_text(encoding='utf-8'))
  if parent_run not in (RUN,origin['parent_run']):raise RuntimeError('Refusing older lineage')
  parent_run=origin['parent_run']
  resume_path=root/'checkpoints/final.ckpt'
  if not resume_path.exists():resume_path=root/'checkpoints/last.ckpt'
  saved=torch.load(resume_path,map_location='cpu',weights_only=False);resume_state=saved['state_dict']
  if (root/'assessment.json').exists():_json(root/f'assessment-before-resume-{saved["global_step"]}.json',json.loads((root/'assessment.json').read_text(encoding='utf-8')))
 elif parent_run!=expected_parent:raise RuntimeError('Inspect changed lineage before dialogue correction')
 parent=SnapshotQueue(base/parent_run/'snapshots').load()
 torch.set_rng_state(parent['torch_rng']);expanded=enlarge_context(parent,512)
 if SHARED_INPUT:expanded={**expanded,'config':{**expanded['config'],'dialogue_conditioned':True}}
 from context_span_reader_20261101 import load_student
 upgraded=load_student(expanded,upgrade_dialogue_output=True);states=upgraded.state_dict()
 expanded={**expanded,'weights':{k:v for k,v in states.items() if not k.startswith('context_reader.')},
   'context_reader_weights':{k:v for k,v in states.items() if k.startswith('context_reader.')},
   'dialogue_generator_version':'shared-conditioned-input/4' if SHARED_INPUT else 'separate-output-shared-encoder-decoder/2'}
 del upgraded
 data=json.loads((ROOT/'dialogue_data/polish-dialogue-curriculum.json').read_text(encoding='utf-8'))
 root.mkdir(exist_ok=resume_path is not None)
 if resume_path is None:_json(root/'origin.json',dict(parent_run=parent_run,step=parent['step']))
 _json(root/'status.json',dict(state='preparing',pid=os.getpid(),parent_run=parent_run))
 try:
  module=DialogueTraining(expanded,data);module.report_root=root
  if resume_state is not None:module.load_state_dict(resume_state,strict=True)
  if FULL_EPOCH:_json(root/'sentence-curriculum.json',dict(stage='complete_responses_up_to_160_bytes',current_examples=len(module.epoch_dialogues),available_cumulative={k:len(v) for k,v in module.sentence_stages.items()},no_target_truncation=True,selection='at least five words, dictionary verb and terminal punctuation; heuristic, not proof of grammatical or factual correctness'))
  before=evaluate(module.model)
  _json(root/('baseline-reading-resume.json' if resume_path else 'baseline-reading.json'),before)
  protected=json.loads((root/'baseline-reading.json').read_text(encoding='utf-8'))
  # Retention must survive the context migration before any dialogue update.
  old_assessment=json.loads((base/parent_run/'assessment.json').read_text(encoding='utf-8'))['reading']
  if resume_path is None and any(before[k]['exact']!=old_assessment[k]['exact'] for k in ('context','transfer')):raise RuntimeError('Context migration changed old reading')
  baseline=assess_answers(module.model,data['validation'][:3]);_json(root/'baseline-answers.json',baseline)
  module.train()
  steps=(len(module.epoch_dialogues)+1)//2 if FULL_EPOCH else 40
  engine=Trainer(accelerator='auto',devices=1,max_steps=steps,max_epochs=-1,max_time='00:01:30:00' if FULL_EPOCH else '00:00:12:00',
   callbacks=[ModelCheckpoint(dirpath=root/'checkpoints',save_last=True,save_top_k=0,every_n_train_steps=5),QualityCheck(root,protected)],
   logger=CSVLogger(str(root),name='metrics'),enable_progress_bar=False,enable_model_summary=False,
   gradient_clip_val=1.,log_every_n_steps=1,num_sanity_val_steps=0)
  engine.fit(module,train_dataloaders=loader(steps),ckpt_path=resume_path);engine.save_checkpoint(root/'checkpoints/final.ckpt')
  result=dict(reading=evaluate(module.model),answers=assess_answers(module.model,data['test'][:5]),updates=engine.global_step,
    parent_run=parent_run,source_context=512,max_complete_answer=384,qualified_for_deployment=False,
    real_examples_seen=module.lesson_cursor if FULL_EPOCH else None,
    epoch_examples=len(module.epoch_dialogues) if FULL_EPOCH else None,
    epoch_complete=module.lesson_cursor==len(module.epoch_dialogues) if FULL_EPOCH else None)
  _json(root/'assessment.json',result)
  payload=export(module,engine,parent_run,root);advance(RUN,parent_run)
  _json(root/'status.json',dict(state='finished',step=payload['step'],updates=engine.global_step))
  print(json.dumps(dict(event='dialogue_finished',updates=engine.global_step,step=payload['step'])),flush=True)
 except BaseException as exc:
  _json(root/'status.json',dict(state='failed',error=repr(exc)));raise
if __name__=='__main__':main()
