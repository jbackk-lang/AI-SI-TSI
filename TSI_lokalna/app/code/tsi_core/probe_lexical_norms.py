from pathlib import Path
import torch,json
from system import TSISystem
from word_language import tokenize,WordInstructionBridge
ROOT=Path(__file__).parent;torch.set_num_threads(1)
system=TSISystem(ROOT/'artifacts/best/word_lexical_1950.pt');model=system.language;groups={'argument_name':[],'context_word':[]}
with torch.no_grad():
 for step in range(1902,1951,4):
  rows=torch.load(ROOT/f'artifacts/word_lexical_comparison/lexical/step_{step}.pt',weights_only=True,map_location='cpu')['last_batch']
  for row in rows:
   tokens=tokenize(row['text']);words=[x[0] for x in tokens];v=model.vectors(words);base=WordInstructionBridge.vectors(model,words);norm=(v-base).norm(dim=-1)
   spans={(row['spans'][0],row['spans'][1]+1),(row['spans'][2],row['spans'][3]+1)}
   for j,(_,a,b) in enumerate(tokens):groups['argument_name' if (a,b) in spans else 'context_word'].append(float(norm[j]))
report={'scope':'Training-only token features; repeated tokens count per occurrence; baseline vectors normalized; norms not causal proof','groups':{g:{'n':len(v),'mean_residual_norm':sum(v)/len(v),'max_residual_norm':max(v)} for g,v in groups.items()}}
(ROOT.parents[1]/'outputs/TSI_JEZYK_CECHY_NORMY_TRENING.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(report,flush=True)
