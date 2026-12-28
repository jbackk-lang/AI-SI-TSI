"""Continue one ordered curriculum; no duplicated trainer, no endless retries."""
import json,os,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).parent;RUNS=ROOT/'tsi_rebuild_20261028/runs'
lock=ROOT/'source-training-controller-20261101.lock'
handle=lock.open('x');handle.write(str(os.getpid()));handle.flush()
def status(value):
 (ROOT/'source-training-controller-20261101.json').write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
try:
 if '--resume-boundary' in sys.argv:
  boundary_status=json.loads((RUNS/'dictionary-boundary-8m-20261101-1/status.json').read_text(encoding='utf-8'))
  pid=boundary_status.get('pid')
  if pid:
   try:os.kill(pid,0)
   except OSError:pass
   else:raise RuntimeError('Boundary process still exists; refusing a duplicate')
  status(dict(state='resuming_boundary_checkpoint',pid=os.getpid()))
  with (ROOT/'boundary-training-20261101.stdout.log').open('a',encoding='utf-8') as out,(ROOT/'boundary-training-20261101.stderr.log').open('a',encoding='utf-8') as err:
   done=subprocess.run([sys.executable,'-X','utf8','-B',str(ROOT/'train_dictionary_fields_20261101.py'),'--boundary-correction','--resume'],cwd=ROOT,stdout=out,stderr=err,timeout=1500,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
  if done.returncode:raise RuntimeError('Boundary continuation failed; inspect its log')
 status(dict(state='waiting_for_boundary_correction',pid=os.getpid()))
 deadline=time.monotonic()+1800
 while time.monotonic()<deadline:
  path=RUNS/'dictionary-boundary-8m-20261101-1/status.json'
  state=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
  if state.get('state')=='failed':raise RuntimeError('Boundary correction failed; inspect its error log')
  if state.get('state')=='finished' and not path.with_name('training.lock').exists():break
  time.sleep(5)
 else:raise RuntimeError('Current training did not complete within the bounded wait')
 report=json.loads((RUNS/'dictionary-boundary-8m-20261101-1/assessment.json').read_text(encoding='utf-8'))
 retained=report['retained']
 if not retained.get('logic_verified') or any(retained[k]['exact']<retained[k]['total']-2 for k in ('copy','fields','plan')):
  raise RuntimeError('Retention check requires diagnosis before the next stage')
 status(dict(state='source_context_training',pid=os.getpid(),previous=report['updates']))
 with (ROOT/'source-context-training-20261101.stdout.log').open('w',encoding='utf-8') as out,(ROOT/'source-context-training-20261101.stderr.log').open('w',encoding='utf-8') as err:
  completed=subprocess.run([sys.executable,'-X','utf8','-B',str(ROOT/'train_dictionary_fields_20261101.py'),'--source-context'],
      cwd=ROOT,stdout=out,stderr=err,timeout=1500,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
 if completed.returncode:raise RuntimeError('Source-context training failed; inspect its log')
 report=json.loads((RUNS/'source-context-8m-20261101-1/assessment.json').read_text(encoding='utf-8'))
 from source_context_curriculum_20261101 import assessment_cases
 from train_dictionary_fields_20261101 import assess
 from tsi_rebuild_20261028.dictionary_read import load_model
 from tsi_rebuild_20261028.snapshots import _json
 import torch
 torch.set_num_threads(2);model=load_model('source-context-8m-20261101-1')
 full=assess(model,assessment_cases())
 full['abstained_with_answer_available']=sum(r['expected']!='BRAK' and r['text']=='BRAK' for r in full['outputs'])
 full['failed_to_abstain_when_missing']=sum(r['expected']=='BRAK' and r['text']!='BRAK' for r in full['outputs'])
 full['always_abstain_baseline']=24
 full['scope']='controlled short source fragments; not unrestricted web comprehension'
 full['by_topic']={topic:dict(exact=sum(r['exact'] for r in full['outputs'] if r['topic']==topic),
     total=sum(r['topic']==topic for r in full['outputs'])) for topic in sorted({r['topic'] for r in full['outputs']})}
 _json(RUNS/'source-context-8m-20261101-1/complete-context-assessment.json',full)
 status(dict(state='finished_requires_raw_answer_review',pid=None,assessment=full,
             note='One bounded context stage completed; no application weights replaced and no automatic repeated block.'))
except BaseException as exc:
 status(dict(state='needs_diagnosis',pid=None,error=repr(exc)));raise
finally:handle.close();lock.unlink(missing_ok=True)
