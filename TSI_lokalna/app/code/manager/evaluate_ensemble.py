from full_coverage import *
from runtime import ExperimentalManager

RUN=HERE/'ensemble_selection_artifacts';DEST=OUT/'ensemble_selection'

def main():
 selection=json.loads((DEST/'report.json').read_text(encoding='utf-8'));assert selection['status']=='development_gate_met_final_deferred'
 p=json.loads((HERE/'polish_contextual_artifacts/protocol.json').read_text(encoding='utf-8'))
 protocol=json.loads((RUN/'protocol.json').read_text(encoding='utf-8'));protocol.update(final=p['final'],dev=p['dev']);save_json(RUN/'protocol.json',protocol)
 manager=ExperimentalManager(dict(model_kind='learned_ensemble',checkpoint=str(RUN/'best.pt'),sha256=sha(RUN/'best.pt')));torch.set_num_threads(2)
 phrase='wykonaj samo wyznaczenie pierwiastków pomijając grafikę'
 with torch.no_grad():known=int(manager.model.run([phrase])[0].argmax(-1))==0
 # All final rows are evaluated, with no model/configuration changes after opening.
 tests={}
 for name,rows in [('fresh_final',p['final']),('old_retention',p['old_retention'])]:
  records=[]
  for start in range(0,len(rows),16):
   batch=rows[start:start+16];texts=[r['text'] for r in batch]
   with torch.no_grad():scores=manager.model.run(texts)[0];parent=manager.model.parent.run(texts)[0]
   for row,pred,old in zip(batch,scores.argmax(-1),parent.argmax(-1)):
    records.append(dict(text=row['text'],expected=LABELS[row['label']],predicted=LABELS[int(pred)],correct=int(pred)==row['label'],parent_correct=int(old)==row['label']))
   save_json(DEST/'final_progress.json',dict(split=name,done=len(records),n=len(rows)));print(json.dumps(dict(split=name,done=len(records))),flush=True)
  tests[name]=dict(before=sum(r['parent_correct'] for r in records),after=sum(r['correct'] for r in records),n=len(records),lost=sum(r['parent_correct'] and not r['correct'] for r in records),rows=records)
 save_json(DEST/'report.json',dict(status='completed',selected='mixture',selection=selection,tests=tests,known_regression_fixed=known,encoder=p['encoder'],activated=False,scope='External HerBERT language foundation; synthetic bounded five-class task; expressions supplied separately.'))
 print(json.dumps(dict(tests={k:[v['before'],v['after'],v['n'],v['lost']] for k,v in tests.items()},known_regression_fixed=known)),flush=True)

if __name__=='__main__':main()
