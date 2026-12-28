from pathlib import Path
import sys,json,copy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import torch
from language_rehearsal import data,RehearsalWriter,phase,evaluate
ROOT=Path(__file__).resolve().parents[1]

def topic(row):
 if row['task']=='legacy':return 'polecenia'
 e=row['plan'][0]
 return 'geometria' if e in (0,1,2,7) else 'masa_predkosc' if e in (3,4) else 'objetosc_czas'

def run(seed):
 torch.set_num_threads(1);torch.manual_seed(seed);rows=[dict(r,topic=topic(r)) for r in data()];vocab=['<pad>','<bos>','<eos>']+sorted({w for r in rows for w in r['text'].split()});model=RehearsalWriter(len(vocab),192);reports=[];learned=[];out=ROOT/f'language_curriculum/seed{seed}';out.mkdir(parents=True,exist_ok=True)
 for stage,new in enumerate(['polecenia','geometria','masa_predkosc','objetosc_czas']):
  before=copy.deepcopy(model.state_dict());old_validation=[r for r in rows if r['topic'] in learned and r['split']=='validation'];old_score=evaluate(model,old_validation,vocab)['meaning_preserved'] if old_validation else 0
  learned.append(new);training=[r for r in rows if r['topic'] in learned and r['split']=='train'];validation=[r for r in rows if r['topic'] in learned and r['split']=='validation'];history=phase(model,training,validation,vocab)
  after_score=evaluate(model,old_validation,vocab)['meaning_preserved'] if old_validation else 0
  status='accepted' if after_score>=old_score else 'rolled_back_validation_regression'
  if status!='accepted':model.load_state_dict(before)
  results={name:evaluate(model,[r for r in rows if r['topic']==name and r['split']=='test'],vocab) for name in learned}
  entry=dict(stage=stage,topic=new,status=status,old_validation_before=old_score,old_validation_after=after_score,training_examples=len(training),history=history,tests=results);reports.append(entry);torch.save(dict(state_dict=model.state_dict(),vocab=vocab,hidden=192,learned_topics=learned),out/f'stage{stage}.pt')
  print(json.dumps(dict(seed=seed,stage=stage,topic=new,status=status,tests={k:{m:v[m] for m in ['total','meaning_preserved','exact']} for k,v in results.items()})),flush=True)
  if status!='accepted':break
 (out/'report.json').write_text(json.dumps(dict(schema='tsi.language_curriculum/1',seed=seed,parameters=sum(p.numel() for p in model.parameters()),stages=reports,scope='Four cumulative synthetic topics; all earlier training rows replayed. Validation guards rollback. Frozen tests are diagnostic, never used to select stage/checkpoint; repeated known tests, not new-language generalization.'),ensure_ascii=False,indent=2),encoding='utf-8')
for seed in [17,29,43]:run(seed)
