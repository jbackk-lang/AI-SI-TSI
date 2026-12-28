from pathlib import Path
import hashlib,itertools,json,sys,torch
W=Path(__file__).resolve().parent;APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
sys.path.insert(0,str(APP));from learned_logic_kernel import LogicOperatorJoint
torch.set_num_threads(1)
folder=APP/'artifacts/learned_logic';manifest=json.loads((folder/'active.json').read_text());p=folder/'operators.pt'
assert hashlib.sha256(p.read_bytes()).hexdigest()==manifest['sha256']
model=LogicOperatorJoint();model.load_state_dict(torch.load(p,weights_only=True,map_location='cpu'));model.eval()
values={'F':-1,'U':0,'T':1};states={v:k for k,v in values.items()}
def teacher(op,a,b=0):
 if op=='NOT':return -a
 if op=='BUF':return a
 if op=='AND':return min(a,b)
 if op=='OR':return max(a,b)
 if op=='NAND':return -min(a,b)
 if op=='NOR':return -max(a,b)
 if op=='IMPLIES':return max(-a,b)
 if op in ('EQUIV','XNOR'):return min(max(-a,b),max(-b,a))
 if op=='XOR':return min(max(a,b),-min(a,b))
 raise ValueError(op)
rows=[]
for op in ('NOT','BUF','AND','OR','NAND','NOR','IMPLIES','EQUIV','XNOR','XOR'):
 for a,b in itertools.product(values, values if op not in ('NOT','BUF') else ['U']):
  text=f'{op} {a}' if op in ('NOT','BUF') else f'{a} {op} {b}'
  expected=states[teacher(op,values[a],values[b])];actual=model.answer_logic(text)['text']
  rows.append(dict(expression=text,expected=expected,actual=actual,correct=actual==expected))
for text,expected in [('NOT (T AND U) OR F','U'),('F IMPLIES (T AND U)','T'),('(T OR U) AND NOT F','T'),('NOT (U OR T)','F')]:
 actual=model.answer_logic(text)['text'];rows.append(dict(expression=text,expected=expected,actual=actual,correct=actual==expected))
result=dict(correct=sum(r['correct'] for r in rows),total=len(rows),weights_changed=False,checkpoint_sha256=manifest['sha256'],rows=rows)
out=W/'dialogue-evidence-20261024-v1/logic-recall.json';out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k!='rows'}))
assert all(r['correct'] for r in rows)
