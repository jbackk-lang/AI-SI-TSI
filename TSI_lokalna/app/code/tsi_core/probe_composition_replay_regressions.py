from pathlib import Path
import json,torch,collections
from system import TSISystem
ROOT=Path(__file__).parent;torch.set_num_threads(1);out=ROOT.parents[1]/'outputs/TSI_KOMPOZYCJE_REPLAY_REGRESJE_DIAGNOZA.json'
if out.exists():raise RuntimeError('Already audited')
old=json.loads((ROOT.parents[1]/'outputs/TSI_JEZYK_CECHY_SZERSZY_TEST.json').read_text(encoding='utf-8'));a=list(old['arms'].values())[1];report=json.loads((ROOT.parents[1]/'outputs/TSI_KOMPOZYCJE_REPLAY_STARA_RETENCJA.json').read_text(encoding='utf-8'));b=list(report['arms'].values())[1];rows=json.loads((ROOT/'artifacts/lexical_broad_validation_frozen.json').read_text(encoding='utf-8'));indices=[i for i,row in enumerate(rows) if (a['answers'][i]==row['gold'] and b['answers'][i]!=row['gold']) or (a['semantic_correct'][i] and not b['semantic_correct'][i])]
selected=[rows[i] for i in indices];ps=[]
for path in [ROOT/'artifacts/best/word_lexical_1950.pt',ROOT/'artifacts/composition_replay_comparison/expanded_replay/step_2050.pt']:
 system=TSISystem(path);ps.append(system.language.interpret_batch([x['instruction'] for x in selected]))
cases=[];counts=collections.Counter()
for i,row,x,y in zip(indices,selected,*ps):
 kind='semantic' if a['semantic_correct'][i] else 'source_chance_correct_answer';counts[kind]+=1;opchanged=x['operator']!=y['operator'];argschanged=x['arguments']!=y['arguments'];counts['operator_changed']+=int(opchanged);counts['arguments_changed']+=int(argschanged);cases.append({'index':i,'kind':kind,'row':row,'source_parse':x,'candidate_parse':y,'source_answer':a['answers'][i],'candidate_answer':b['answers'][i]})
out.write_text(json.dumps({'scope':'READONLY exposed TEST diagnosis, NEVER train these names/rows','counts':dict(counts),'cases':cases},ensure_ascii=False,indent=2),encoding='utf-8');print(dict(counts));print([(x['kind'],x['row']['operator'],x['source_parse'],x['candidate_parse']) for x in cases],flush=True)
