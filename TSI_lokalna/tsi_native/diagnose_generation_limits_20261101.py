"""Read-only audit of EOS, byte budgets, cached/full decoder and wall time."""
import io,json,math,time
from pathlib import Path
import torch
from context_span_reader_20261101 import load_student
from dialogue_generator_20261101 import pack,logits,encode_dialogue,generate
from tsi_rebuild_20261028.core import BOS,EOS,PAD,SEP,decode
from tsi_rebuild_20261028.incremental import DecoderCache
from tsi_rebuild_20261028.snapshots import SnapshotQueue,_json
from conditional_dialogue_learning_20261101 import held_grounded

ROOT=Path(__file__).parent
torch.set_num_threads(1)
trial=ROOT/'tsi_rebuild_20261028/runs/dialogue-lightning-pl-8m-20261101-5'
origin=json.loads((trial/'origin.json').read_text(encoding='utf-8'))
native=SnapshotQueue(trial.parent/origin['parent_run']/'snapshots').load()
path=trial/'checkpoints/last.ckpt'
for attempt in range(5):
 before=path.stat();raw=path.read_bytes();after=path.stat()
 if before.st_mtime_ns==after.st_mtime_ns and len(raw)==after.st_size:
  checkpoint=torch.load(io.BytesIO(raw),map_location='cpu',weights_only=False);break
 time.sleep(.2)
else:raise RuntimeError('Training checkpoint is changing; retry the read-only audit later')
state={k.removeprefix('model.'):v for k,v in checkpoint['state_dict'].items()}
payload={**native,'weights':{k:v for k,v in state.items() if not k.startswith('context_reader.')},
 'context_reader_weights':{k:v for k,v in state.items() if k.startswith('context_reader.')}}
model=load_student(payload);model.eval();del raw,state,payload
data=json.loads((ROOT/'dialogue_data/polish-dialogue-curriculum.json').read_text(encoding='utf-8'))
grounded=held_grounded(True,True);cases=[grounded[0],grounded[-1],data['validation'][0]]
reports=[]
with torch.no_grad():
 for row in cases:
  s,_,_=pack([dict(source=row['source'],answer='x')],'cpu')
  memory,padding=encode_dialogue(model,s);cache=DecoderCache(model,memory,padding)
  token=torch.tensor([[BOS]]);choices=[];raw_scores=[];eos_probabilities=[];started=time.perf_counter()
  for index in range(model.config['max_context']):
   score=model.dialogue_output(cache.step(token,index))[0,0]
   if index<32:raw_scores.append(score.clone())
   score=score.clone();score[[PAD,BOS,SEP]]=-torch.inf
   chosen=int(score.argmax());choices.append(chosen);eos_probabilities.append(float(score.softmax(-1)[EOS]))
   if chosen==EOS:break
   token=torch.tensor([[chosen]])
  seconds=time.perf_counter()-started
  count=len(raw_scores);prefix=torch.tensor([[BOS]+choices[:count-1]])
  full=logits(model,s,prefix)[0];cached=torch.stack(raw_scores)
  difference=float((full-cached).abs().max())
  full[:,[PAD,BOS,SEP]]=-torch.inf
  parity=full.argmax(-1).tolist()==choices[:count]
  budgets=[]
  for budget in (64,384,512):
   begin=time.perf_counter();out=generate(model,[row['source']],max_tokens=budget)[0]
   sequence=choices[:budget];finished=EOS in sequence
   expected=decode(sequence[:sequence.index(EOS)] if finished else sequence)
   budgets.append(dict(budget_byte_tokens=budget,seconds=round(time.perf_counter()-begin,3),
    emitted=out['emitted_tokens'],termination=out['termination'],text=out['text'],
    matches_same_token_trace=out['text']==expected and out['termination']==('model_eos' if finished else 'token_budget')))
  result=dict(source=row['source'],reference=row['answer'],reference_characters=len(row['answer']),
   reference_byte_tokens=len(row['answer'].encode())+1,input_byte_tokens=s.shape[1],
   cached_full_logit_difference=difference,cached_full_argmax_equal=parity,
   trace_seconds=round(seconds,3),trace_steps=len(choices),eos_selected=choices[-1]==EOS,
   final_eos_probability=eos_probabilities[-1],eos_probability_first_32=eos_probabilities[:32],budgets=budgets)
  reports.append(result)
  print(json.dumps(dict(case=len(reports),steps=len(choices),eos=result['eos_selected'],decoder_parity=parity,budgets=[(r['budget_byte_tokens'],r['emitted'],r['termination']) for r in budgets])),flush=True)
report=dict(absolute_step=checkpoint['tsi_parent_step']+checkpoint['global_step'],
 input_context_byte_tokens=model.config['max_context'],default_output_byte_tokens=384,
 generation_wall_time_limit=None,training_time_limit_minutes=90,weights_modified=False,
 unicode_example=dict(text='Zażółć gęślą jaźń.',characters=len('Zażółć gęślą jaźń.'),byte_tokens=len('Zażółć gęślą jaźń.'.encode())),outputs=reports)
_json(ROOT/'GENERATION_LIMIT_AUDIT_20261101.json',report)
print(json.dumps(dict(event='audit_finished',absolute_step=report['absolute_step'],decoder_parity=all(r['cached_full_argmax_equal'] for r in reports),budget_accounting=all(b['matches_same_token_trace'] for r in reports for b in r['budgets']))),flush=True)
