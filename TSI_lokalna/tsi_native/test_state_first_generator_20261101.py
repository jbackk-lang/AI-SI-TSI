"""Same held-out tasks: learned readout -> validated state vs raw dialogue."""
import json,time
from pathlib import Path
import torch
from context_span_reader_20261101 import load_student
from state_first_generator_20261101 import plan,render_report,facts
from source_context_curriculum_20261101 import assessment_cases,FAMILIES
from tsi_rebuild_20261028.snapshots import SnapshotQueue,_json
from tsi_rebuild_20261028.learning_head import head_run
from dialogue_generator_20261101 import generate
from mandatory_logic_runtime import MandatoryLogic

ROOT=Path(__file__).parent
def main():
 torch.set_num_threads(2);run=head_run()
 snapshot=SnapshotQueue(ROOT/'tsi_rebuild_20261028/runs'/run/'snapshots').load()
 model=load_student(snapshot);model.eval();outputs=[];started=time.perf_counter()
 for row in assessment_cases():
  body=row['text'].rsplit('\n',1)[0][5:]
  state=plan(model,row['question'],body)
  expected_label=next((name for name,v in row['slots'].items() if v['value']==row['answer']),None)
  exact=(state['status']=='supported' and len(state['selected'])==1 and state['selected'][0]['value']==row['answer'] and state['selected'][0]['label']==expected_label) if row['answer_present'] else state['status']=='not_found' and not state['selected']
  outputs.append(dict(question=row['question'],context=body,expected=row['answer'],exact=exact,state=state,report=render_report(state)))
  if len(outputs)%12==0:print(json.dumps(dict(event='state_check',done=len(outputs),exact=sum(x['exact'] for x in outputs))),flush=True)
 extras=[]
 for index,family in enumerate(FAMILIES):
  seed=assessment_cases()[8*index];body=seed['text'].rsplit('\n',1)[0][5:]
  state=plan(model,'Podaj obie podane wartości wraz z ich znaczeniem',body)
  expected={(k,v['value']) for k,v in seed['slots'].items()}
  exact=state['status']=='supported' and {(f['label'],f['value']) for f in state['selected']}==expected
  extras.append(dict(kind='two_parallel_facts',exact=exact,state=state))
 for body,question in [('Objętość: 3 l. Objętość: 6 l.','Jaka jest objętość?'),('Czynsz: 900 zł. Czynsz: 1200 zł.','Ile wynosi czynsz?')]:
  state=plan(model,question,body);extras.append(dict(kind='conflicting_values',exact=state['status']=='conflicting_data' and not state['selected'],state=state))
 for body,question in [('', 'Co wiesz?'),('Tu nie ma nazwanych pól.','Jaka jest objętość?')]:
  state=plan(model,question,body);extras.append(dict(kind='unsupported_input',exact=state['status']=='unresolved' and not state['selected'],state=state))
 from context_transfer_check_20261101 import CASES
 for question,body,expected in CASES:
  state=plan(model,question,body)
  exact=(state['status']=='not_found' and not state['selected']) if expected is None else state['status']=='supported' and len(state['selected'])==1 and state['selected'][0]['value']==expected
  extras.append(dict(kind='transfer_values_and_roles',exact=exact,expected=expected,state=state))
 # Free neural text stays separate. It never receives the expected test answer.
 comparisons=[]
 for case in [outputs[0],next(x for x in outputs if x['expected']=='BRAK')]:
  state=case['state'];selected=' '.join(f['label']+': '+f['value']+'.' for f in state['selected'])
  source='U: '+(selected or case['context'])+'\n'+case['question']+'?\nA:'
  raw=generate(model,[source],max_tokens=128)[0]
  comparisons.append(dict(question=case['question'],state=state,structured_report=render_report(state),neural_reply=raw,neural_reply_requires_review=True))
 # Read-only prototype: original qualified controls must be retained.
 expected={**snapshot['weights'],**snapshot['context_reader_weights']}
 retained=dict(checkpoint_weights_identical=all(torch.equal(v,model.state_dict()[k]) for k,v in expected.items()),formal_rules_verified=MandatoryLogic().verify())
 assert retained['checkpoint_weights_identical']
 report=dict(run=run,step=snapshot['step'],main=dict(exact=sum(x['exact'] for x in outputs),total=len(outputs)),
  extra=dict(exact=sum(x['exact'] for x in extras),total=len(extras)),outputs=outputs,extra_outputs=extras,
  comparisons=comparisons,retained=retained,seconds=round(time.perf_counter()-started,2),weights_modified=False,
  learned_values=True,explicit_validators=True,report_renderer='deterministic, not scored as free neural language',
  wave_particle_classifier_implemented=False,physical_trajectory_generator_implemented=False)
 _json(ROOT/'STATE_FIRST_PILOT_20261101.json',report)
 print(json.dumps({k:report[k] for k in ('step','main','extra','seconds','weights_modified')}),flush=True)

if __name__=='__main__':main()
