from pathlib import Path
import torch,json,shutil,hashlib
from system import TSISystem
ROOT=Path(__file__).parent;torch.set_num_threads(1)
path=ROOT/'artifacts/word_lexical_comparison/lexical/step_1950.pt';best=ROOT/'artifacts/best/word_lexical_1950.pt'
if not best.exists():shutil.copy2(path,best)
fixture=json.loads((ROOT/'artifacts/lexical_broad_validation_frozen.json').read_text(encoding='utf-8'))
d=json.loads((ROOT.parents[1]/'outputs/TSI_JEZYK_CECHY_SZERSZY_TEST.json').read_text(encoding='utf-8'));base,candidate=list(d['arms'].values())
ids=[j for j,x in enumerate(fixture) if (base['answers'][j]==x['gold'] and candidate['answers'][j]!=x['gold']) or (base['semantic_correct'][j] and not candidate['semantic_correct'][j])]
source=torch.load(ROOT/'artifacts/word_frame_curriculum/balanced_frames/step_1900.pt',weights_only=True,map_location='cpu')
report={'scope':'Read-only ablation on exposed regression cases; restored heads diagnostic only, no new training or deployment','saved_candidate':str(best),'sha256':hashlib.sha256(best.read_bytes()).hexdigest(),'cases':[]}
for mode in ['joint_candidate','source_heads_restored']:
 system=TSISystem(path)
 if mode=='source_heads_restored':
  state=system.language.state_dict()
  for k,v in source['weights'].items():
   if k.startswith(('operator.','arguments.','attention_score.','attention_delta.')):state[k]=v
  system.language.load_state_dict(state)
 parsed=system.language.interpret_batch([fixture[j]['instruction'] for j in ids])
 for j,p in zip(ids,parsed):
  x=fixture[j];out=system.answer_parsed(x['facts'],p)
  if mode=='joint_candidate':report['cases'].append({'index':j,'row':x,'source_answer':base['answers'][j],'source_semantic_correct':base['semantic_correct'][j],'joint_candidate':out})
  else:next(c for c in report['cases'] if c['index']==j)[mode]=out
(ROOT.parents[1]/'outputs/TSI_JEZYK_CECHY_REGRESJE.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(report,flush=True)
