from portable_paths import artifact_path
from pathlib import Path
import torch
from tsi import TSI
from network import collate
from logic import LearnedLogic,OPERATORS
class TSILogic:
 def __init__(self,checkpoint):
  cp=torch.load(checkpoint,weights_only=True,map_location='cpu')
  self.base=TSI(artifact_path(cp['base_path'],cp['base_sha']))
  if self.base.checkpoint_sha256!=cp['base_sha']:raise ValueError('Logic checkpoint base SHA mismatch')
  if cp.get('model_kind','probabilities_only')!='probabilities_only':raise ValueError('This interface requires the probabilities-only logic checkpoint')
  self.logic=LearnedLogic();self.logic.load_state_dict(cp.get('logic_weights',cp.get('weights')));self.logic.eval()
 def apply(self,operator,left,right=None):
  if operator not in OPERATORS:raise ValueError('Unknown operator')
  if right is None:right=left
  return self.logic(left,right,torch.full(left.shape[:-1],OPERATORS.index(operator),dtype=torch.long)).softmax(-1)
 def evaluate(self,facts,expression):
  # Tree traversal only routes structured operands to learned operations.
  # No truth table, name comparison or symbolic answer solver is used here.
  if isinstance(expression,str):
   return self.base.model(*collate([dict(facts=facts,query=expression)],self.base.contract['max_name']))[0].softmax(-1)
  if isinstance(expression,int) and expression in [0,1,2]:return torch.nn.functional.one_hot(torch.tensor([expression]),3).float()
  if not isinstance(expression,list) or len(expression) not in [2,3]:raise ValueError('Structured expression expected')
  operator=expression[0]
  if (operator=='NOT' and len(expression)!=2) or (operator!='NOT' and len(expression)!=3):raise ValueError('Operator arity mismatch')
  left=self.evaluate(facts,expression[1]);right=self.evaluate(facts,expression[2]) if len(expression)==3 else left
  return self.apply(operator,left,right)
 def reply(self,facts,expression):
  if len(facts)>self.base.contract['max_facts']:raise ValueError('Too many facts')
  with torch.inference_mode():prob=self.evaluate(facts,expression)[0]
  return dict(answer=['prawda','fałsz','nieznane'][int(prob.argmax())],probabilities=prob.tolist(),scope='structured expression; learned operators')
