"""Reproduce the authored lexical-memory diagnostic; labels are never used by the reader."""
from pathlib import Path
import sys,json,time,argparse,hashlib
MANAGER=Path(__file__).resolve().parents[1];sys.path.insert(0,str(MANAGER))
from lexical_matrix_memory import LexicalMatrixMemory
parser=argparse.ArgumentParser();parser.add_argument('--out',type=Path);args=parser.parse_args()
memory=LexicalMatrixMemory();suites=[];start=time.perf_counter()
for name in ('acceptance','challenge','fresh'):
 path=MANAGER/'tests'/('lexical_memory_'+name+'.json');data=json.loads(path.read_text(encoding='utf-8'));rows=[]
 for row in data['cases']:
  result=memory.inspect(row['text']);dense=memory.inspect(row['text'],quantized=False)
  equal={k:v for k,v in result.items() if k!='quantized'}=={k:v for k,v in dense.items() if k!='quantized'}
  if row['kind']=='sense':
   actual=[m['sense'] or 'ambiguous' for m in result['mentions'] if set(m['candidates']) & {'area','field_physics','field_agriculture','root_math','element_chemistry'}]
   expected=row['expected'];expected=['area','field_physics'] if expected=='two_fields' else [expected] if isinstance(expected,str) else expected
  elif row['kind']=='polarity':actual=result['constraints'].get(row['target']);expected=row['expected']
  elif row['kind']=='frame':actual=result['constraints'];expected=row['expected']
  else:actual=result['needs_clarification'];expected=True
  rows.append({'text':row['text'],'correct':actual==expected,'actual':actual,'expected':expected,'quantization_exact':equal})
 suites.append({'name':name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'correct':sum(r['correct'] for r in rows),'total':len(rows),'cases':rows})
report={'schema':'tsi.lexical_matrix_experiment/1','status':'experimental_not_active','stats':memory.stats(),'suites':suites,'elapsed_seconds':time.perf_counter()-start,'scope':'Authored development sets, including repaired cases. Not an independent estimate of unrestricted language understanding. No native core training or active reader replacement.'}
if args.out:args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'stats':report['stats'],'suites':[{k:v for k,v in s.items() if k!='cases'} for s in suites],'elapsed_seconds':report['elapsed_seconds']},ensure_ascii=False,indent=2));sys.exit(0 if all(s['correct']==s['total'] and all(r['quantization_exact'] for r in s['cases']) for s in suites) else 1)
