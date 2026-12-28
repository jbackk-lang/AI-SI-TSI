from pathlib import Path
import ast,json,itertools,torch
from system import TSISystem
from language_selector import LanguageSelector
ROOT=Path(__file__).parent;torch.set_num_threads(1);OUT=ROOT.parents[1]/'outputs/TSI_KONTEKST_SELEKTOR_STRATY_KOSZT.json'
if OUT.exists():raise RuntimeError('Completed report exists; do not duplicate')
report=json.loads((ROOT.parents[1]/'outputs/TSI_KONTEKST_SELEKTOR_MALY_TEST.json').read_text(encoding='utf-8'));rows=json.loads((ROOT/'artifacts/projected_selector_small_validation_frozen.json').read_text(encoding='utf-8'));paths=list(report['arms']);arms=list(report['arms'].values());indices=set()
for arm in arms[1:]:
 indices.update(i for i,(b,c) in enumerate(zip(arms[0]['semantic_correct'],arm['semantic_correct'])) if b and not c)
 indices.update(i for i,row in enumerate(rows) if arms[0]['answers'][i]==row['gold'] and arm['answers'][i]!=row['gold'])
# Compile ONLY independent test reference function; never import validator with side effects.
tree=ast.parse((ROOT/'validate_guarded_operator_small.py').read_text(encoding='utf-8'));fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='ref');ns={};exec(compile(ast.Module(body=[fn],type_ignores=[]),'<diagnostic_gold_reference>','exec'),ns);ref=ns['ref']
models=[TSISystem(p) if j<2 else LanguageSelector.from_checkpoint(p) for j,p in enumerate(paths)]
cases=[]
for i in sorted(indices):
 row=rows[i];pred=[(m.language if j<2 else m).interpret(row['instruction']) for j,m in enumerate(models)]
 result={p:dict(correct_counterfactual=0,n=0,original_parse=q) for p,q in zip(paths,pred)}
 names=[n for n,v in row['facts']]
 for states in itertools.product(range(3),repeat=len(names)):
  mapping=dict(zip(names,states));facts=[(n,mapping[n]) for n in names];g=ref(row['operator'],mapping[row['arguments'][0]],mapping[row['arguments'][-1]])
  for path,m,q in zip(paths,models,pred):
   out=m.answer_parsed(facts,q);answer=['prawda','fałsz','nieznane'].index(out['answer']);result[path]['correct_counterfactual']+=answer==g;result[path]['n']+=1
 cases.append(dict(index=i,group=row['group'],gold_operator=row['operator'],gold_arguments=row['arguments'],original_source_semantic_correct=arms[0]['semantic_correct'][i],models=result))
OUT.write_text(json.dumps(dict(scope='Readonly revealed-test consequence diagnosis ONLY. Gold reference labels counterfactual facts, never supplies inference answers or TRAIN examples. Native frozen NN memory/logic calculates each answer from existing learned parse. No parameter/threshold update.',cases=cases),ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps([dict(index=c['index'],group=c['group'],gold=c['gold_operator'],results={p:dict(operator=v['original_parse']['operator'],arguments=v['original_parse']['arguments'],correct=v['correct_counterfactual'],n=v['n']) for p,v in c['models'].items()}) for c in cases],ensure_ascii=True),flush=True)
