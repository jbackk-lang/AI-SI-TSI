from pathlib import Path
import torch,json
from system import TSISystem
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1)
rows=[]
for step in range(1802,1901,10):rows.extend(torch.load(ROOT/f'artifacts/word_frame_curriculum/balanced_frames/step_{step}.pt',weights_only=True,map_location='cpu')['last_batch'])
report={'scope':'Read-only fit probe on training rows, not generalization','n':len(rows),'arms':{}}
for path in [ROOT/'artifacts/word_attention_supervision/native_CE/step_1700.pt',ROOT/'artifacts/word_frame_curriculum/random_control/step_1900.pt',ROOT/'artifacts/word_frame_curriculum/balanced_frames/step_1900.pt']:
 system=TSISystem(path);g={'n':0,'operator':0,'arguments':0,'exact':0}
 for start in range(0,len(rows),64):
  batch=rows[start:start+64];pred=system.language.interpret_batch([r['text'] for r in batch])
  for r,p in zip(batch,pred):
   op=LANGUAGE_OPERATORS[r['operator']];count=1 if op in ['READ','NOT'] else 2
   args=[r['text'][r['spans'][2*h]:r['spans'][2*h+1]+1] for h in range(count)]
   o=p['operator']==op;a=p['arguments']==args;g['n']+=1;g['operator']+=o;g['arguments']+=a;g['exact']+=o and a
 report['arms'][str(path)]=g;print(str(path),g,flush=True)
(ROOT.parents[1]/'outputs/TSI_RAMY_PROGRAM_DOPASOWANIE.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
