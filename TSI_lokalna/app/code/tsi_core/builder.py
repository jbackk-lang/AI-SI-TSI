"""TIMDRWorkflow-driven constructor with explicit domain adapter contracts."""
from pathlib import Path
import hashlib,json,sys
sys.path.insert(0,str(Path(__file__).parent/'vendor'))
from timdr_workflow import TIMDRWorkflow,WorkflowPlan
from timdr_ai_core import ProtocolError
from network import AddressedMemoryNetwork
ROOT=Path(__file__).parent

def fingerprint(value):return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False).encode()).hexdigest()
class NetworkConstructor:
 def __init__(self,contract):
  self.contract=json.loads(json.dumps(contract));self.fingerprint=fingerprint(self.contract)
  self.plan=WorkflowPlan.freeze(route='text',clock='training_update',anchor='frozen_input_contract',calibration={'contract_hash':self.fingerprint,'source_commit':'3e38210'})
  self.workflow=TIMDRWorkflow(self.plan,{'claims':self.claims,'sources':self.sources,'candidate':self.candidate,'validation':self.validation})
 def claims(self,ctx):
  raw=ctx['raw']
  if fingerprint(raw)!=self.fingerprint:raise ProtocolError('Frozen contract changed')
  if raw.get('state_count')!=3 or raw.get('task')!='variable_binding':raise ProtocolError('Unsupported task; define a new explicit adapter')
  if raw.get('max_facts',0)<1 or raw.get('max_name',0)<1 or raw.get('parameter_budget',0)<1:raise ProtocolError('Invalid input contract')
  return {'needs':['shared_symbol_identity','addressed_fact_memory','three_state_decision'],'max_facts':raw['max_facts'],'max_name':raw['max_name']}
 def sources(self,ctx):
  provenance=json.loads((ROOT/'provenance.json').read_text())
  for name,sha in provenance['files'].items():
   if hashlib.sha256((ROOT/'vendor'/name).read_bytes()).hexdigest()!=sha:raise ProtocolError('Coordinator source changed')
  return {'coordinator':provenance,'data_kind':'synthetic explicit records','labels':'provided only by training/evaluation generator','holdout_policy':ctx['raw']['holdout_policy'],'physical_branch_mapping':'none: text route, neural adapters are hypotheses'}
 def candidate(self,ctx):
  choices=[]
  for width in [32,48,64,96,128]:
   model=AddressedMemoryNetwork(width=width,max_name=ctx['raw']['max_name'],max_facts=ctx['raw']['max_facts']);n=sum(p.numel() for p in model.parameters())
   if n<=ctx['raw']['parameter_budget']:choices.append({'width':width,'parameters':n})
  if not choices:raise ProtocolError('No architecture fits the frozen budget')
  chosen=choices[-1]
  return {'model_kind':'addressed_memory_v1',**chosen,'max_name':ctx['raw']['max_name'],'max_facts':ctx['raw']['max_facts'],'blocks':['shared_bidirectional_character_GRU','learned_key_value_attention','learned_ternary_classifier'],'selection_rule':'largest registered width within budget; selected without holdout access'}
 def validation(self,ctx):
  c=ctx['states']['candidate']
  if c['parameters']>ctx['raw']['parameter_budget']:raise ProtocolError('Parameter budget exceeded')
  return {'construction_status':'valid_contract','contract_hash':self.fingerprint,'evidence_status':'INCONCLUSIVE','limitations':['structured records supplied as input','not a free language model','no equivalence between GRU/attention and physical TIMDR operators']}
 def build(self):
  trace=self.workflow.run(self.contract);c=trace['states']['candidate'];model=AddressedMemoryNetwork(width=c['width'],max_name=c['max_name'],max_facts=self.contract['max_facts'])
  return model,trace
