from pathlib import Path
import torch,json
from system import TSISystem
ROOT=Path(__file__).parent;torch.set_num_threads(1);out=ROOT.parents[1]/'outputs/TSI_SLOWNIK_2100_REGRESJE_DIAGNOZA.json'
if out.exists():raise RuntimeError('Already audited')
original=json.loads((ROOT.parents[1]/'outputs/TSI_JEZYK_CECHY_SZERSZY_TEST.json').read_text(encoding='utf-8'));oldbaseline=list(original['arms'].values())[1];oldreport=json.loads((ROOT.parents[1]/'outputs/TSI_KONTEKST_SLOWNIK_STARA_RETENCJA.json').read_text(encoding='utf-8'));newreport=json.loads((ROOT.parents[1]/'outputs/TSI_KONTEKST_SLOWNIK_SZERSZY_TEST.json').read_text(encoding='utf-8'));cases=[]
for name,rows,baseline,arms in [('old_vs1950',json.loads((ROOT/'artifacts/lexical_broad_validation_frozen.json').read_text(encoding='utf-8')),oldbaseline,list(oldreport['arms'].values())),('new_vs2050',json.loads((ROOT/'artifacts/context_vocabulary_broad_validation_frozen.json').read_text(encoding='utf-8')),list(newreport['arms'].values())[0],list(newreport['arms'].values())[1:])]:
 for mode,arm in zip(['control','diverse'],arms):
  selected=[(i,row) for i,row in enumerate(rows) if baseline['semantic_correct'][i] and not arm['semantic_correct'][i]]
  if not selected:continue
  sourcepath=ROOT/'artifacts/best/word_lexical_1950.pt' if name=='old_vs1950' else ROOT/'artifacts/best/word_composition_replay_2050.pt';source=TSISystem(sourcepath).language;candidate=TSISystem(ROOT/'artifacts/context_vocabulary_comparison'/mode/'step_2100.pt').language;texts=[x['instruction'] for i,x in selected];a=source.interpret_batch(texts);b=candidate.interpret_batch(texts)
  for (i,row),x,y in zip(selected,a,b):cases.append({'dataset':name,'arm':mode,'index':i,'row':row,'source_parse':x,'candidate_parse':y})
report={'scope':'READONLY exposed TEST diagnostic only, NEVER use actual test names/rows as training targets','cases':cases};out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print([(x['dataset'],x['arm'],x['row']['operator'],x['source_parse'],x['candidate_parse']) for x in cases],flush=True)
