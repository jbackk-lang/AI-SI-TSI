from pathlib import Path
import json,hashlib,torch,shutil
W=Path(__file__).resolve().parent
ROOT=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
STAGE=W/'logic-panel-deploy';STAGE.mkdir(exist_ok=True)
source=(W/'logic_operator_joint.py').read_text(encoding='utf-8')
source=source.replace('from math_context_joint import MathContextJoint,restore_math_context','')
source=source[:source.index('    def checkpoint(')]
source=source.replace('start,end=expression_span(prompt);text=normalize_expression(prompt[start:end])','text=normalize_expression(prompt)')
source=source.replace('class LogicOperatorJoint(MathContextJoint):','class LogicOperatorJoint(nn.Module):\n    def __init__(self):\n        super().__init__()\n        self.logic_operator=nn.Sequential(nn.Linear(11,32),nn.Tanh(),nn.Linear(32,3))')
(STAGE/'learned_logic_kernel.py').write_text(source,encoding='utf-8')
cp=torch.load(W/'logic-operator-matrix-v1/candidate.pt',map_location='cpu',weights_only=True)
torch.save({k:v for k,v in cp['weights'].items() if k.startswith('logic_operator.')},STAGE/'operators.pt')
manifest={'schema':'tsi.learned-logic/1','parameters':483,'logic':'strong_Kleene','sha256':hashlib.sha256((STAGE/'operators.pt').read_bytes()).hexdigest(),'source_format':cp['format'],'atomic_check':'39/39','fresh_nested':'100/100'}
(STAGE/'active.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
assistant=(ROOT/'assistant.py').read_text(encoding='utf-8')
assistant=assistant.replace("  from learned_logic_service import route as logic_route\n  logical=logic_route(self,mode,text,data)\n  if logical is not None:return logical\n",'')
needle=" def route(self,mode,text,data,session):\n"
assert assistant.count(needle)==1
assistant=assistant.replace(needle,needle+"  from learned_logic_service import route as logic_route\n  logical=logic_route(self,mode,text,data)\n  if logical is not None:return logical\n")
assistant=assistant.replace('def status(self):return dict(',"def status(self):return dict(learned_logic=json.loads((self.root/'artifacts/learned_logic/active.json').read_text(encoding='utf-8')),")
(STAGE/'assistant.py').write_text(assistant,encoding='utf-8')
print(STAGE)
