"""Compare against current deployed ensemble, including its three fresh gains."""
from full_coverage import *
from runtime import ExperimentalManager
import shutil
RUN=HERE/'polish_residual_artifacts';DEST=OUT/'polish_residual'

def main(model_kind='pretrained_residual'):
 if (DEST/'evaluation.json').exists():raise RuntimeError('Candidate already evaluated')
 report=json.loads((DEST/'report.json').read_text(encoding='utf-8'));assert report['selected']>0
 p=json.loads((RUN/'protocol.json').read_text(encoding='utf-8'))
 current=json.loads((HERE/'active_manager.json').read_text(encoding='utf-8'));assert current['model_kind']=='learned_ensemble'
 baseline=json.loads((OUT/'ensemble_selection/report.json').read_text(encoding='utf-8'))
 verified=json.loads((OUT/'ensemble_selection/active_manifest.json').read_text(encoding='utf-8'));assert current==verified
 source=RUN/'best.pt';snapshot=RUN/'evaluation_candidate.pt';shutil.copy2(source,snapshot)
 manager=ExperimentalManager(dict(model_kind=model_kind,checkpoint=str(snapshot),sha256=sha(snapshot)));torch.set_num_threads(4)
 tests={}
 old=json.loads((ART/'fixtures.json').read_text(encoding='utf-8'))
 for name,rows in [('fresh_final',p['final']),('old_retention',old['combinations'])]:
  predictions=measure_direct(manager.model,rows)
  previous=baseline['tests'][name]['rows'];assert len(previous)==len(rows)
  records=[]
  for r,a,b in zip(rows,previous,predictions['rows']):
   assert r['text']==a['text']==b['text'] and LABELS[r['label']]==a['expected']==b['expected']
   records.append(dict(**b,parent_correct=a['correct']))
  tests[name]=dict(before=sum(r['parent_correct'] for r in records),after=sum(r['correct'] for r in records),n=len(records),lost=sum(r['parent_correct'] and not r['correct'] for r in records),rows=records)
  print(json.dumps(dict(split=name,before=tests[name]['before'],after=tests[name]['after'],lost=tests[name]['lost'])),flush=True)
 with torch.no_grad():known=int(manager.model.run(['wykonaj samo wyznaczenie pierwiastków pomijając grafikę'])[0].argmax(-1))==0
 result=dict(status='completed',selected=report['selected'],tests=tests,known_regression_fixed=known,starting_active=current,checkpoint=str(snapshot),checkpoint_sha256=sha(snapshot),activated=False,scope='Same fixed80 benchmark, previously evaluated for the ensemble. No final80 examples used for training or checkpoint selection. Repeated benchmark evaluation is not a new independent test.',encoder=p['encoder'])
 save_json(DEST/'evaluation.json',result)

if __name__=='__main__':main()
