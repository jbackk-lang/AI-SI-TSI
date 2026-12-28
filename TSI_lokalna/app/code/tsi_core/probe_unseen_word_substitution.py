from pathlib import Path
import torch,json
from system import TSISystem
ROOT=Path(__file__).parent;torch.set_num_threads(1);out=ROOT.parents[1]/'outputs/TSI_JEZYK_NOWE_SLOWA_ABLACJA.json'
if out.exists():raise RuntimeError('Already exists')
rows=[r for r in json.loads((ROOT/'artifacts/lexical_broad_validation_frozen.json').read_text(encoding='utf-8')) if r['group'].startswith('unseen_distractor')]
system=TSISystem(ROOT/'artifacts/best/word_lexical_1950.pt');changes={'zgodnie':'opierając','podanymi':'tymi','informacjami':'danymi','obliczeniu':'ocenie'};report={'scope':'READ-ONLY exposed fixture word substitutions, diagnostic only, no inference preprocessing/training; altered words may also change context semantics/style','arms':{}}
for mode in ['unchanged']+list(changes)+['all_four']:
 predictions=[]
 for start in range(0,len(rows),64):
  texts=[]
  for row in rows[start:start+64]:
   text=row['instruction']
   for old,new in changes.items():
    if mode==old or mode=='all_four':text=text.replace(old,new).replace(old.capitalize(),new.capitalize())
   texts.append(text)
  predictions.extend(system.language.interpret_batch(texts))
 stats={'n':len(rows),'operator':0,'arguments':0,'exact':0};correct=[]
 for row,p in zip(rows,predictions):
  o=p['operator']==row['operator'];a=p['arguments']==row['arguments'][:1 if row['operator'] in ['READ','NOT'] else 2];stats['operator']+=int(o);stats['arguments']+=int(a);stats['exact']+=int(o and a);correct.append(bool(o and a))
 if mode=='unchanged':baseline=correct
 stats['lost_exact']=sum(b and not c for b,c in zip(baseline,correct));stats['gained_exact']=sum(not b and c for b,c in zip(baseline,correct));report['arms'][mode]=stats;print(mode,stats,flush=True)
out.write_text(json.dumps(report,indent=2),encoding='utf-8')
