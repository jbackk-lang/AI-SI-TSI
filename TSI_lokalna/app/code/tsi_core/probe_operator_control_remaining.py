from pathlib import Path
import torch,json,collections
from system import TSISystem
ROOT=Path(__file__).parent;torch.set_num_threads(1);out=ROOT.parents[1]/'outputs/TSI_OPERATORY_KONTROLA_POZOSTALE_BLEDY.json'
if out.exists():raise RuntimeError('Already audited')
rows=json.loads((ROOT/'artifacts/operator_control_broad_validation_frozen.json').read_text(encoding='utf-8'));report=json.loads((ROOT.parents[1]/'outputs/TSI_OPERATORY_KONTROLA_NOWY_SZERSZY_TEST.json').read_text(encoding='utf-8'));arm=list(report['arms'].values())[1];model=TSISystem(ROOT/'artifacts/operator_readout_repair/control/step_50.pt');counts=collections.Counter();cases=[]
ids=[i for i,row in enumerate(rows) if not arm['semantic_correct'][i]];selected=[rows[i] for i in ids];ps=model.language.interpret_batch([r['instruction'] for r in selected])
for i,row,p in zip(ids,selected,ps):
 expected_args=row['arguments'][:1 if row['operator'] in ['READ','NOT'] else 2];op_ok=p['operator']==row['operator'];args_ok=p['arguments']==expected_args;answer_ok=arm['answers'][i]==row['gold'];kind='operator' if not op_ok and args_ok else 'arguments' if op_ok and not args_ok else 'operator_and_arguments' if not op_ok and not args_ok else 'memory_or_logic';counts[kind]+=1;counts['wrong_answer']+=int(not answer_ok);cases.append({'row':row,'parse':p,'operator_correct':op_ok,'arguments_correct':args_ok,'answer_correct':answer_ok,'category':kind})
out.write_text(json.dumps({'scope':'Read-only NEW test revealed now diagnostic, NEVER use actual testnames/rows as training','counts':dict(counts),'cases':cases},indent=2,ensure_ascii=False),encoding='utf-8');print(dict(counts),flush=True)
