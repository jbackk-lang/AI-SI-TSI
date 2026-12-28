from pathlib import Path
import json,torch
from language_selector import LanguageSelector
ROOT=Path(__file__).parent;torch.set_num_threads(1)
model=LanguageSelector.from_checkpoint(ROOT/'artifacts/lexical_selector/step_100.pt');rows=torch.load(ROOT/'artifacts/lexical_selector/training_rows.pt',weights_only=True)['rows'];cache=torch.load(ROOT/'artifacts/lexical_selector/training_features.pt',weights_only=True)
groups={};examples=[]
for begin in range(0,len(rows),64):
 batch=rows[begin:begin+64];features,outputs=model.features([x['text'] for x in batch])
 for j,row in enumerate(batch):
  index=begin+j
  if not bool(cache['usable'][index]):continue
  label=int(cache['targets'][index]);g=groups.setdefault(str(label),{'n':0,'new_duplicate_binary':0,'old_duplicate_binary':0,'operators_disagree':0,'arguments_disagree':0});g['n']+=1
  parsed=[]
  for o,p,t in outputs:
   op=int(o[j].argmax());count=1 if op in [0,6] else 2;ids=p[j].argmax(-1).tolist()[:count];parsed.append((op,[t[j][i][0] for i in ids]))
  old,new=parsed;g['new_duplicate_binary']+=len(new[1])==2 and new[1][0]==new[1][1];g['old_duplicate_binary']+=len(old[1])==2 and old[1][0]==old[1][1];g['operators_disagree']+=old[0]!=new[0];g['arguments_disagree']+=old[1]!=new[1]
  if label==0:examples.append({'text':row['text'],'old':old,'new':new})
report={'scope':'TRAINING exclusive-correct rows only; consistency features are outputs of neural parsers, no inference answer rule','groups':groups,'older_only_correct_examples':examples}
(ROOT.parents[1]/'outputs/TSI_SELEKTOR_CECHY_SPOJNOSCI_DIAGNOZA.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(groups,flush=True)
