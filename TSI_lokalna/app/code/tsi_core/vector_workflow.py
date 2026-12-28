"""Local explicit workflow references; command semantics remain learned by TSI."""
from pathlib import Path
import argparse,json,math,os,hashlib
from system import TSISystem

def finite_vector(value):
 if not isinstance(value,list) or len(value)!=96 or any(isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) for x in value):raise ValueError('Each vector must contain96finite numbers')
 return list(value)

def execute_workflow(document,system=None):
 if not isinstance(document,dict) or not isinstance(document.get('vectors'),dict) or not isinstance(document.get('steps'),list):raise ValueError('Expected vectors mapping and steps list')
 if not document['steps'] or len(document['steps'])>100:raise ValueError('Expected1..100explicitsteps')
 values={name:finite_vector(v) for name,v in document['vectors'].items()}
 if any(not isinstance(name,str) or not name for name in values):raise ValueError('Expected nonempty vector names')
 # Resolve the whole reference graph before computing. No command meaning is parsed here.
 declared=set(values)
 for i,step in enumerate(document['steps']):
  if not isinstance(step,dict) or not isinstance(step.get('command'),str) or not step['command'].strip() or len(step['command'])>512:raise ValueError(f'Invalid command at step{i+1}')
  if step.get('left') not in declared or step.get('right') not in declared:raise ValueError(f'Unknown or future input at step{i+1}')
  result=step.get('result')
  if not isinstance(result,str) or not result or result in declared:raise ValueError(f'Result must be a new nonempty name at step{i+1}')
  if step.get('task_context','six_ops') not in ['six_ops','difference_order']:raise ValueError(f'Unsupported explicit task context at step{i+1}')
  declared.add(result)
 root=Path(__file__).parent;cfg=json.loads((root/'active_system.json').read_text());protected={v:hashlib.sha256((root/v).read_bytes()).hexdigest() for k,v in cfg.items() if k.endswith('_checkpoint') and isinstance(v,str) and (root/v).exists()};system=system or TSISystem();trace=[];zero=[0.]*96
 for i,step in enumerate(document['steps']):
  lf=dict(payloads=[values[step['left']],zero,zero],roles=[0,1,2]);rf=dict(payloads=[zero,values[step['right']],zero],roles=[2,0,1]);reply=system.english_vector_action_reply(step['command'],lf,rf,step.get('task_context','six_ops'));values[step['result']]=finite_vector(reply['vector']);trace.append(dict(step=i+1,command=step['command'],left=step['left'],right=step['right'],result=step['result'],reply=reply))
 if any(hashlib.sha256((root/p).read_bytes()).hexdigest()!=sha for p,sha in protected.items()):raise RuntimeError('Protected model file changed during workflow')
 return dict(status='completed',vectors=values,trace=trace,model_ids={k:v for k,v in cfg.items() if k.endswith('model_id')},protected_model_files_unchanged=True,verified=False,scope='Explicit named vector workflow using bounded learned English operations; no free-text program parsing; approximate outputs and unverified relation estimates')

if __name__=='__main__':
 parser=argparse.ArgumentParser(description='Run an explicit local TSI vector workflow');parser.add_argument('input');parser.add_argument('--output',required=True);args=parser.parse_args();document=json.loads(Path(args.input).read_text(encoding='utf-8-sig'));result=execute_workflow(document);destination=Path(args.output);temporary=destination.with_name(destination.name+'.tmp');temporary.write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8');os.replace(temporary,destination);print(json.dumps(dict(status=result['status'],steps=len(result['trace']),output=str(destination.resolve())),ensure_ascii=False))
