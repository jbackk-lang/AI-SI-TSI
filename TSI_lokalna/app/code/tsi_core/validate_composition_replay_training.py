from pathlib import Path
import torch,json
from system import TSISystem
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1);out=ROOT.parents[1]/'outputs/TSI_KOMPOZYCJE_REPLAY_WALIDACJA_TRENING.json'
if out.exists():raise RuntimeError('Audit exists')
split=torch.load(ROOT/'artifacts/composition_replay_comparison/expanded_replay/split.pt',weights_only=True);rows=[dict(split['rows'][i],diagnostic_group='held_whole_frame_TRAIN_validation') for i in split['validation_indices']]
rows.extend(dict(x,diagnostic_group='footer_TRAIN_'+x['group']) for x in torch.load(ROOT/'artifacts/footer_contrast_training/rows.pt',weights_only=True)['rows'])
report={'scope':'Whole-frame TRAIN validation excluded from replay + all840footerTRAINrows; not independent finaltest; no TEST labels; read-only no training','arms':{}};baseline=None
for name,path in [('source1950',ROOT/'artifacts/best/word_lexical_1950.pt'),('source2000',ROOT/'artifacts/word_footer_contrast/contrast/step_2000.pt'),('control2050',ROOT/'artifacts/composition_replay_comparison/control/step_2050.pt'),('expanded2050',ROOT/'artifacts/composition_replay_comparison/expanded_replay/step_2050.pt')]:
 model=TSISystem(path).language;groups={};correct=[];examples=[]
 for start in range(0,len(rows),64):
  batch=rows[start:start+64];ps=model.interpret_batch([x['text'] for x in batch])
  for j,(row,p) in enumerate(zip(batch,ps)):
   idx=start+j;op=LANGUAGE_OPERATORS[row['operator']];count=1 if op in ['READ','NOT'] else 2;args=[row['text'][row['spans'][h]:row['spans'][h+1]+1] for h in [0,2]][:count];o=p['operator']==op;a=p['arguments']==args;c=o and a;correct.append(bool(c));g=groups.setdefault(row['diagnostic_group'],{'n':0,'operator':0,'arguments':0,'exact':0,'lost':0,'gained':0});g['n']+=1;g['operator']+=int(o);g['arguments']+=int(a);g['exact']+=int(c)
   if baseline is not None:g['lost']+=int(baseline[idx] and not c);g['gained']+=int(not baseline[idx] and c)
   if baseline is not None and baseline[idx] and not c and len(examples)<20:examples.append({'TRAINrow':row,'prediction':p})
 if baseline is None:baseline=correct
 report['arms'][name]={'groups':groups,'lost_TRAIN_examples':examples};print(name,groups,flush=True)
out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
