"""Audit the bounded goal against current artifacts; no success by report title alone."""
from pathlib import Path
import json,hashlib
from datetime import datetime,timezone

HERE=Path(__file__).resolve().parent;OUT=HERE.parents[1]/'outputs/tsi_manager_2026-10-15'
def read(path):return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def examples(value):
 if isinstance(value,dict):
  if isinstance(value.get('text'),str) and 'label' in value:yield value
  else:
   for item in value.values():yield from examples(item)
 elif isinstance(value,list):
  for item in value:yield from examples(item)

def main():
 dest=OUT/'composite_selection_verified';verification=read(dest/'verification.json');evaluation=read(OUT/'composite_selection/evaluation.json')
 protocol=read(HERE/'composite_selection_artifacts/protocol.json');active=read(HERE/'active_manager.json');manifest=read(dest/'active_manifest.json')
 final=protocol['final'];texts={r['text'] for r in final};assert len(texts)==len(final)==80
 assert [sum(r['label']==i for r in final) for i in range(5)]==[16]*5
 training_keys=('train','old_train','base','focus','mixed','human_train','experience_train')
 datasets=[];overlap=[]
 for path in sorted(HERE.glob('*artifacts/protocol.json')):
  data=read(path);rows=[]
  for key in training_keys:rows.extend(examples(data.get(key,[])))
  if isinstance(data.get('data'),dict):rows.extend(examples(data['data'].get('train',[])))
  hit=sorted(texts&{r['text'] for r in rows});overlap.extend(hit)
  datasets.append(dict(protocol=str(path),training_rows_checked=len(rows),overlap=hit))
 assert not overlap,overlap
 f=verification['final'];old=verification['retention'];assert f==evaluation['tests']['fresh_final'] and old==evaluation['tests']['old_retention']
 assert f['n']==80 and f['after']==sum(r['correct'] for r in f['rows']) and f['after']/80>=.90
 assert len(f['rows'])==80 and {r['text'] for r in f['rows']}==texts and f['lost']==0
 for row in f['rows']:
  assert row['correct']==(row['expected']==row['predicted'])
  assert not row['parent_correct'] or row['correct']
 assert old['n']==len(old['rows'])==240 and old['after']==240 and old['lost']==0 and all(r['correct'] for r in old['rows'])
 original=read(OUT/'ensemble_selection/report.json')['tests']['fresh_final']['rows'];now={r['text']:r for r in f['rows']}
 assert all(now[r['text']]['correct'] for r in original if r['parent_correct'])
 assert verification['execution_n']==len(verification['checks'])==10
 assert verification['execution_passed']==sum(r['passed'] for r in verification['checks']) and verification['execution_passed']>=9
 assert all(r['passed'] for r in verification['smoke']) and all(r['passed'] for r in verification['gained_answer_executions'])
 assert verification['known_regression_fixed'] and verification['inference_batch_and_repeat_consistent']
 assert verification['activated'] and verification['bounded_threshold_met']
 assert active==manifest and active['model_kind']=='composite_residual' and sha(active['checkpoint'])==active['sha256']
 previous=read(dest/'rollback_manifest.json');assert active['rollback']==previous==evaluation['starting_active']
 assert Path(previous['checkpoint']).is_file() and sha(previous['checkpoint'])==previous['sha256']
 protected=read(HERE/'artifacts/protected_sources.json');assert len(protected)==11 and all(sha(path)==digest for path,digest in protected.items())
 provenance=(dest/'POCHODZENIE.md').read_text(encoding='utf-8');assert 'CC BY' in provenance and 'HerBERT' in provenance
 result=dict(status='complete_bounded_goal_verified',final_correct=f['after'],final_n=80,final_lost=0,retention_correct=240,retention_n=240,execution_passed=verification['execution_passed'],execution_n=10,gained_execution_passed=sum(r['passed'] for r in verification['gained_answer_executions']),activated=True,rollback_verified=True,protected_sources_unchanged=11,literal_training_overlap=0,datasets=datasets,active_checkpoint=active['checkpoint'],active_sha256=active['sha256'],scope='Synthetic fixed80 benchmark of five Polish intents; expression supplied separately. Benchmark evaluated previously for other candidates; no claim of single-use independent confirmation, real-user accuracy, universal language understanding or language pretraining by TSI from scratch.')
 result['audited_at_utc']=datetime.now(timezone.utc).isoformat()
 (dest/'COMPLETION_AUDIT.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps({k:v for k,v in result.items() if k!='datasets'},ensure_ascii=False),flush=True)

if __name__=='__main__':main()
