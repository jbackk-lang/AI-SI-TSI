"""Causal test: raw selection versus teacher-known start, same fixed weights."""
import json,time
from pathlib import Path
import torch
from tsi_rebuild_20261028.core import TSIRebuilt
from tsi_rebuild_20261028.snapshots import SnapshotQueue,_json
from tsi_rebuild_20261028.learning_head import head_run
from tsi_rebuild_20261028.prepare_meanings import make_example

ROOT=Path(__file__).parent
torch.set_num_threads(2);run=head_run();folder=ROOT/'tsi_rebuild_20261028/runs'/run
snapshot=SnapshotQueue(folder/'snapshots').load();model=TSIRebuilt(**snapshot['config']);model.load_state_dict(snapshot['weights']);model.eval()
data=json.loads((ROOT/'tsi_rebuild_20261028/daily_dictionary_curriculum_20261101.json').read_text(encoding='utf-8'))
cases=[make_example(record,'znaczenie',reverse) for record in data['test'] for reverse in (False,True)]
original=model._field_start
def assess(oracle):
 outputs=[]
 for offset in range(0,len(cases),4):
  batch=cases[offset:offset+4]
  starts=torch.tensor([r['start'] for r in batch])
  if oracle:
   def known_start(memory,padding,source):
    result=memory.new_zeros(source.shape);result.scatter_(1,starts.to(source.device)[:,None],1.);return result
   model._field_start=known_start
  else:model._field_start=original
  out=model.generate_many([r['text'] for r in batch],max_tokens=52,task='field')
  selected=model.last_field_start.argmax(-1).tolist()
  for r,o,index in zip(batch,out,selected):
   outputs.append(dict(input=r['text'],expected=r['answer'],expected_start=r['start'],selected_start=index,
       start_correct=index==r['start'],**o,exact=o['text']==r['answer'] and o['termination']=='model_eos'))
 model._field_start=original
 return dict(exact=sum(r['exact'] for r in outputs),total=len(outputs),correct_starts=sum(r['start_correct'] for r in outputs),outputs=outputs)
report=dict(run=run,step=snapshot['step'],raw=assess(False),teacher_known_start=assess(True),weights_changed=False,
            oracle_is_diagnostic_only=True,answer_substitution=False)
_json(folder/'selection-diagnosis.json',report)
print(json.dumps({key:{k:v for k,v in report[key].items() if k!='outputs'} for key in ('raw','teacher_known_start')}),flush=True)
