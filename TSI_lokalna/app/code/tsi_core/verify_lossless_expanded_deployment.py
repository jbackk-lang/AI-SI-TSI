from pathlib import Path
import torch,json,hashlib,random,string,os
from system import TSISystem
ROOT=Path(__file__).parent;OUT=ROOT.parents[1]/'outputs/TSI_WIEKSZY_BEZSTRATNY_WERYFIKACJA.json';STORE=ROOT/'artifacts/lossless_expanded_verification'
if STORE.exists() or OUT.exists():raise RuntimeError('Existing verification inspect before duplicate')
replay=json.loads((ROOT.parents[1]/'outputs/TSI_DZIESIEC_EKSPERYMENTOW_WIEKSZY_RDZEN.json').read_text(encoding='utf-8'));assert replay['status']=='completed'
STORE.mkdir();torch.set_num_threads(1);candidate=ROOT/'artifacts/context_capacity_comparison/large128/initial.pt';source=ROOT/'artifacts/best/word_operator_control_50.pt';cp=torch.load(candidate,weights_only=True);sp=torch.load(source,weights_only=True)
assert all(torch.equal(v,cp['weights'][k]) for k,v in sp['weights'].items())
assert all(torch.count_nonzero(cp['weights'][k]).item()==0 for k in ['expansion_operator.weight','expansion_operator.bias','expansion_arguments.weight','expansion_arguments.bias'])
assert all(torch.isfinite(v).all() for v in cp['weights'].values())
models={'source':TSISystem(source),'candidate':TSISystem(candidate)};hashes={k:hashlib.sha256(p.read_bytes()).hexdigest() for k,p in [('source',source),('candidate',candidate)]}
policy=json.loads((ROOT/'module_policy.json').read_text(encoding='utf-8'))
for item in policy['protected_modules'].values():assert hashlib.sha256((ROOT/item['path']).read_bytes()).hexdigest()==item['sha256']
report=dict(scope='Userauthorizeddeploymentonlylastknownnonregressive checkpoint. This is original largerinitial function-preserving model, not learned improvement. Zeroadditionaloutputs + identicaloldweights preserveSOURCEfunction. All10revealedsuites plus freshindependent cases verify beforelocalactivation; no training.',checkpoint=str(candidate.resolve()),source=str(source.resolve()),hashes=hashes,structural_source_weights_identical=True,extra_outputs_zero=True,experiments=[],fresh={},status='running')
def save():
 tmp=OUT.with_suffix('.tmp');tmp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');os.replace(tmp,OUT)
save()
for index,item in enumerate(replay['selection'],1):
 rows=json.loads(Path(item['fixture']).read_text(encoding='utf-8-sig'));previous=json.loads((ROOT/'artifacts/replay_ten_experiments_large_core'/f'experiment_{index:02d}.json').read_text(encoding='utf-8'))['arms']['source'];parsed=[]
 with torch.no_grad():
  for start in range(0,len(rows),64):parsed.extend(models['candidate'].language.interpret_batch([r['instruction'] for r in rows[start:start+64]]))
 assert all(a==b['parsed'] for a,b in zip(parsed,previous)),'Nonidentical SOURCE parse'
 # Same parsed instructions and bitwiseidenticalmemory/logic imply same answers; also explicitlyrun candidateanswers.
 answers=[]
 for row,p in zip(rows,parsed):answers.append(['prawda','fałsz','nieznane'].index(models['candidate'].answer_parsed(row['facts'],p)['answer']))
 assert answers==[r['answer'] for r in previous]
 report['experiments'].append(dict(index=index,name=item['experiment'],n=len(rows),identical_interpretations=True,identical_answers=True,interpretation_losses=0,answer_losses=0));save();print(json.dumps(dict(verified=index,total=10,n=len(rows))),flush=True)
blocked=set(json.loads((ROOT/'artifacts/composition_contract_v2_corrected/blocked_names_before_training.json').read_text(encoding='utf-8')))
for path in ROOT.glob('artifacts/**/training_names_seen.json'):
 data=json.loads(path.read_text(encoding='utf-8-sig'))
 if isinstance(data,list):blocked.update(x for x in data if isinstance(x,str))
for item in replay['selection']:
 for row in json.loads(Path(item['fixture']).read_text(encoding='utf-8-sig')):blocked.update(row['arguments']);blocked.update(x[0] for x in row['facts'])
r=random.Random(192836475);seen=set();abc=string.ascii_letters+string.digits
bodies=['nie {a}','{a} i {b}','{a} lub {b}','{a} albo {b}','jeżeli {a}, to {b}','{a} wtedy i tylko wtedy gdy {b}','wartość {a}'];ops=['NOT','AND','OR','XOR','IMPLIES','EQUIV','READ']
def fresh():
 for _ in range(10000):
  n=''.join(r.choices(abc,k=r.choice([4,8,12])))
  if n not in blocked and n not in seen:seen.add(n);return n
 raise RuntimeError('Name generator exhausted')
rows=[]
for op,body in zip(ops,bodies):
 for av in range(3):
  for bv in range(3):
   a=fresh();b=fresh()
   for order in range(2):rows.append(dict(facts=[(a,av),(b,bv)][::(-1 if order else 1)],instruction=('Wykonaj obliczenie dla poniższego zadania: '+body+'. Po rozwiązaniu zadania zwróć otrzymaną wartość.').format(a=a,b=b)))
(STORE/'fresh_cases_frozen.json').write_text(json.dumps(rows,ensure_ascii=False),encoding='utf-8');answers={};parsed={}
for arm,system in models.items():
 with torch.no_grad():parsed[arm]=system.language.interpret_batch([x['instruction'] for x in rows])
 answers[arm]=[system.answer_parsed(x['facts'],p)['answer'] for x,p in zip(rows,parsed[arm])]
assert parsed['source']==parsed['candidate'] and answers['source']==answers['candidate']
report['fresh']=dict(n=len(rows),names_disjoint=True,all9statepairs=True,both_fact_orders=True,identical_interpretations=True,identical_answers=True,scope='Nonregression/source-equivalence verification only, not perfect correctness orgeneralNL readiness')
for k,p in [('source',source),('candidate',candidate)]:assert hashlib.sha256(p.read_bytes()).hexdigest()==hashes[k]
report['status']='completed';report['eligible_for_local_activation']=True;save();print('Losslessexpandedverificationcomplete/noanswerorparseloss',flush=True)
