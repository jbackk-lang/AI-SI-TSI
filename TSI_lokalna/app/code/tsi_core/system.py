from portable_paths import artifact_path
from pathlib import Path
import torch,json,hashlib
from language import InstructionBridge,interpret
from logic_engine import TSILogic
class TSISystem:
 def __init__(self,language_checkpoint=None,logic_checkpoint=None,*,enable_pointers_160=True):
  root=Path(__file__).parent
  active=None
  use_default_checkpoints=language_checkpoint is None and logic_checkpoint is None
  if language_checkpoint is None:
   active=json.loads((root/'active_system.json').read_text(encoding='utf-8'))
   if active.get('status')!='active':raise ValueError('No active TSI language checkpoint')
   for kind in ['language','logic','memory']:
    path=root/active[kind+'_checkpoint']
    if hashlib.sha256(path.read_bytes()).hexdigest()!=active[kind+'_sha']:raise ValueError('Active '+kind+' checkpoint SHA mismatch')
   language_checkpoint=root/active['language_checkpoint']
   if logic_checkpoint is None:logic_checkpoint=root/active['logic_checkpoint']
  self.active_configuration=active
  cp=torch.load(language_checkpoint,weights_only=True,map_location='cpu')
  self.reasoning=TSILogic(logic_checkpoint or root/'artifacts/best/logic_100.pt')
  self.word_mode=cp.get('model_kind') in ['word_instruction_bridge','word_attention_bridge','word_scaled_attention','word_lexical_attention','word_lexical_scaled','word_joint_pointer','word_context_expansion','word_language_expanded_core','word_vector_geometry_core']
  if self.word_mode:
   from word_language import WordInstructionBridge
   if cp['base_sha']!=self.reasoning.base.checkpoint_sha256:raise ValueError('Language checkpoint base SHA mismatch')
   if cp.get('model_kind')=='word_vector_geometry_core':
    from word_vector_geometry_core import WordVectorGeometryCore
    self.language=WordVectorGeometryCore(self.reasoning.base.model,expansion_width=cp['expansion_width'])
   elif cp.get('model_kind')=='word_language_expanded_core':
    from word_language_expanded_core import WordLanguageExpandedCore
    self.language=WordLanguageExpandedCore(self.reasoning.base.model,expansion_width=cp['expansion_width'])
   elif cp.get('model_kind')=='word_context_expansion':
    from word_context_expansion import WordContextExpansion
    self.language=WordContextExpansion(self.reasoning.base.model,expansion_width=cp['expansion_width'])
   elif cp.get('model_kind')=='word_joint_pointer':
    from word_joint_pointer import WordJointPointer
    self.language=WordJointPointer(self.reasoning.base.model)
   elif cp.get('model_kind')=='word_lexical_scaled':
    from word_lexical_scaled import WordLexicalScaled
    self.language=WordLexicalScaled(self.reasoning.base.model)
   elif cp.get('model_kind')=='word_lexical_attention':
    from word_lexical_attention import WordLexicalAttention
    self.language=WordLexicalAttention(self.reasoning.base.model)
   elif cp.get('model_kind')=='word_scaled_attention':
    from word_scaled_attention import WordScaledAttention
    self.language=WordScaledAttention(self.reasoning.base.model)
   elif cp.get('model_kind')=='word_attention_bridge':
    from word_attention import WordAttentionBridge
    self.language=WordAttentionBridge(self.reasoning.base.model)
   else:self.language=WordInstructionBridge(self.reasoning.base.model)
   self.language.load_trainable_state(cp['weights'])
  elif cp.get('model_kind')=='instruction_bridge':
   self.language=InstructionBridge(cp.get('hidden_width',64));self.language.load_state_dict(cp['weights'])
  else:raise ValueError('Wrong language checkpoint kind')
  self.language_kind=cp['model_kind']
  self.english_language=None
  self.language.eval()
  if active is not None:
   if self.reasoning.base.checkpoint_sha256!=active['memory_sha']:raise ValueError('Active memory mismatch')
   for parameter in self.language.parameters():parameter.requires_grad_(False)
   for parameter in self.reasoning.logic.parameters():parameter.requires_grad_(False)
  if use_default_checkpoints and enable_pointers_160:
   from h512_pointers_160 import install_pointers
   install_pointers(self)
 @property
 def shared_matrix(self):
  """Additive internal TSI branch; existing language and logic weights stay loaded."""
  if not hasattr(self,'_shared_matrix'):
   import sys
   application=Path(__file__).resolve().parents[2]
   if str(application) not in sys.path:sys.path.append(str(application))
   from tsi_shared import MatrixCore
   self._shared_matrix=MatrixCore()
  return self._shared_matrix
 def matrix_reply(self,packet):
  result=self.shared_matrix.run(packet)
  result['native_core_model_id']=(self.active_configuration or {}).get('model_id')
  result['integration']='additive_internal_branch'
  return result
 def workflow_reply(self,task_id,plan,inputs=None,max_steps=None,state_directory=None):
  """Execute and verify an explicit read-only plan with durable recovery."""
  application=Path(__file__).resolve().parents[2]
  folder=Path(state_directory) if state_directory is not None else application/'runtime/tsi_workflows'
  active=json.dumps(self.active_configuration or {},sort_keys=True).encode()
  revision=hashlib.sha256(active+self.shared_matrix.runtime_revision().encode()+Path(__file__).read_bytes()).hexdigest()
  runner=self.shared_matrix.workflow_runner(folder,engine_revision=revision)
  result=runner.run(task_id,plan,inputs,max_steps=max_steps)
  result['native_core_model_id']=(self.active_configuration or {}).get('model_id')
  result['integration']='additive_internal_workflow'
  return result
 def plan_reply(self,text,context=None):
  return self.shared_matrix.plan(text,context)
 def task_reply(self,text,context=None,session='local',language='pl',state_directory=None):
  from tsi_shared.tasks import TaskService
  application=Path(state_directory) if state_directory is not None else Path(__file__).resolve().parents[2]
  return TaskService(application,self.shared_matrix).reply(text,context,session=session,language=language)
 def answer_parsed(self,facts,parsed):
  op=parsed['operator'];args=parsed['arguments']
  if op=='READ':answer=self.reasoning.base.reply(facts,args[0])
  else:
   expression=[op,args[0]] if op=='NOT' else [op,args[0],args[1]]
   answer=self.reasoning.reply(facts,expression)
  return dict(answer=answer['answer'],parsed=parsed,scope='single Polish instruction with externally supplied structured facts',verified=False)
 def reply(self,facts,instruction,language='pl'):
  if language=='pl':
   parsed=self.language.interpret(instruction) if self.word_mode else interpret(self.language,instruction)
   return self.answer_parsed(facts,parsed)
  if language!='en':raise ValueError('Supported input languages: pl/en')
  if self.language_kind not in ['word_context_expansion','word_vector_geometry_core']:raise ValueError('English word substitution requires verified active expanded checkpoint')
  if self.english_language is None:
   from word_english_vectors import EnglishWordVectorSwap
   self.english_language=EnglishWordVectorSwap(self.reasoning.base.model,self.language.expansion_width)
   self.english_language.load_trainable_state({k:v for k,v in self.language.trainable_state().items() if not k.startswith('vector_output.')})
   self.english_language.eval()
   for parameter in self.english_language.parameters():parameter.requires_grad_(False)
  result=self.answer_parsed(facts,self.english_language.interpret(instruction))
  result['input_language']='en'
  result['language_frontend']='known-word lexical vector substitution; not unrestricted English'
  return result

 def relation_reply(self,left,right):
  root=Path(__file__).parent;config=json.loads((root/'active_system.json').read_text(encoding='utf-8'))
  if 'relation_checkpoint' not in config:raise ValueError('No active learnedrelation module')
  path=root/config['relation_checkpoint']
  if hashlib.sha256(path.read_bytes()).hexdigest()!=config['relation_sha']:raise ValueError('Relation checkpoint SHA mismatch')
  cp=torch.load(path,weights_only=True,map_location='cpu')
  if cp['source_sha']!=config['language_sha']:raise ValueError('Relation core does not match activeweights')
  oldpath=artifact_path(cp['old_relation_checkpoint'],cp['old_relation_sha'])
  if hashlib.sha256(oldpath.read_bytes()).hexdigest()!=cp['old_relation_sha']:raise ValueError('Relation readout sourceSHA mismatch')
  from vector_geometric_relation import VectorGeometricRelation
  kind=cp['model_kind']
  if kind=='vector_scale_invariant_relation_residual':
   if cp.get('scale_contract')!='common_pair_rms_epsilon1e-24':raise ValueError('Unknown relation scale contract')
   from vector_scale_relation import VectorScaleInvariantRelation
   relation_class=VectorScaleInvariantRelation
  elif kind=='vector_geometric_relation_residual':relation_class=VectorGeometricRelation
  else:raise ValueError('Unsupported relation model kind')
  old=torch.load(oldpath,weights_only=True,map_location='cpu');module=relation_class(self.language,old['weights'],cp['feature_mean'],cp['feature_std']);module.geometry_head.load_state_dict(cp['weights']);module.eval()
  for parameter in module.parameters():parameter.requires_grad_(False)
  a=torch.tensor(left,dtype=torch.float32).reshape(1,-1);b=torch.tensor(right,dtype=torch.float32).reshape(1,-1)
  if a.shape!=(1,96) or b.shape!=(1,96) or not torch.isfinite(a).all() or not torch.isfinite(b).all():raise ValueError('Expected two finite96vectors')
  with torch.no_grad():vector=module.relation_vector(a,b)[0];probabilities=(10*vector@cp['relation_target_vectors'].T).softmax(-1)
  return dict(relation_vector=vector.tolist(),relation=['left_shorter','equal_length','left_longer'][int(probabilities.argmax())],probabilities=probabilities.tolist(),scope='Learnedrelativevectorlength only; common scale training0.001..4 and zero cases; bounded numeric relation; notlogicaltruth',verified=False)

 def compose_relation_reply(self,a,b,c):
  from vector_relation_composition import VectorRelationComposition
  root=Path(__file__).parent;cfg=json.loads((root/'active_system.json').read_text(encoding='utf-8'));path=root/cfg['composition_checkpoint']
  if hashlib.sha256(path.read_bytes()).hexdigest()!=cfg['composition_sha']:raise ValueError('Composition SHA mismatch')
  cp=torch.load(path,weights_only=True,map_location='cpu')
  if cp['pair_sha']!=cfg['relation_sha'] or cp['source_sha']!=cfg['language_sha']:raise ValueError('Composition source mismatch')
  paircp=torch.load(root/cfg['relation_checkpoint'],weights_only=True,map_location='cpu');proto=paircp['relation_target_vectors'];ab=self.relation_reply(a,b);bc=self.relation_reply(b,c);module=VectorRelationComposition();module.load_state_dict(cp['weights']);module.eval()
  with torch.no_grad():
   left=torch.tensor(ab['probabilities']).reshape(1,3)@proto;right=torch.tensor(bc['probabilities']).reshape(1,3)@proto;vector,logits=module(left,right);prob=logits[0].softmax(-1)
  return dict(relation_vector=vector[0].tolist(),relation=['left_shorter','equal_length','left_longer','composition_indeterminate'][int(prob.argmax())],probabilities=prob.tolist(),scope='Learned qualitative length composition; indeterminate means two categories cannot determineAC, distinct from core logic',verified=False)

 def role_frame_reply(self,payloads,roles,requested_role):
  from vector_role_frame import VectorRoleFrame
  root=Path(__file__).parent;cfg=json.loads((root/'active_system.json').read_text(encoding='utf-8'));path=root/cfg['role_frame_checkpoint']
  if hashlib.sha256(path.read_bytes()).hexdigest()!=cfg['role_frame_sha']:raise ValueError('Role frame SHA mismatch')
  cp=torch.load(path,weights_only=True,map_location='cpu');x=torch.tensor(payloads,dtype=torch.float32);ids=torch.tensor(roles,dtype=torch.long)
  if x.shape!=(3,96) or ids.shape!=(3,) or sorted(ids.tolist())!=[0,1,2] or requested_role not in [0,1,2] or not torch.isfinite(x).all():raise ValueError('Expected three finite96payloads with distinct role IDs0/1/2 and requested role')
  module=VectorRoleFrame();module.load_state_dict(cp['weights']);module.eval()
  with torch.no_grad():v,logits=module(x[None],ids[None],torch.tensor([requested_role]));attention=logits[0].softmax(-1)
  return dict(vector=v[0].tolist(),attention=attention.tolist(),role_requested=requested_role,scope='Learned approximate retrieval using explicit role context, not categories inferred from content',verified=False)

 def vector_from_role_frames(self,left_frame,right_frame):
  operation=self.role_frame_reply(left_frame['payloads'],left_frame['roles'],1)
  left=self.role_frame_reply(left_frame['payloads'],left_frame['roles'],0)
  right=self.role_frame_reply(right_frame['payloads'],right_frame['roles'],0)
  result=self.vector_reply(operation['vector'],left['vector'],right['vector'])
  relation=self.relation_reply(result['vector'],left['vector'])
  return dict(vector=result['vector'],output_length=result['output_length'],relation_to_left=relation,role_attention=dict(operation_left=operation['attention'],object_left=left['attention'],object_right=right['attention']),scope='Approximate neural routing from explicit role frames to frozen vector core; operation supplied by left frame, right operation unused')

 def english_command_vector_reply(self,command,left,right):
  from english_vector_command import EnglishVectorCommand
  if not isinstance(command,str) or not command.strip() or len(command)>512:raise ValueError('Expected a nonempty command up to512characters')
  root=Path(__file__).parent;cfg=json.loads((root/'active_system.json').read_text(encoding='utf-8'));path=root/cfg['english_command_checkpoint']
  if hashlib.sha256(path.read_bytes()).hexdigest()!=cfg['english_command_sha']:raise ValueError('English checkpoint SHA mismatch')
  cp=torch.load(path,weights_only=True,map_location='cpu');module=EnglishVectorCommand();module.load_state_dict(cp['weights']);module.eval()
  signals_path=artifact_path(cfg['vector_operation_signals'],cfg['english_operation_signals_sha'])
  if hashlib.sha256(signals_path.read_bytes()).hexdigest()!=cfg['english_operation_signals_sha']:raise ValueError('Operation signals SHA mismatch')
  signals=torch.load(signals_path,weights_only=True,map_location='cpu')['vectors']
  with torch.no_grad():prob=module([command])[0].softmax(-1);index=int(prob.argmax());operation=signals[index]
  result=self.vector_reply(operation.tolist(),left,right)
  return dict(**result,operation=['lengthen','shorten','sum','difference','midpoint','rotate'][index],operation_vector=operation.tolist(),probabilities=prob.tolist(),command_scope='Six bounded English vector command categories; operands supplied separately; NNclass decoding, no general English or rejection guarantee')

 def english_difference_order_reply(self,command,first_vector,second_vector):
  from english_vector_order import EnglishVectorOrder
  if not isinstance(command,str) or not command.strip() or len(command)>512:raise ValueError('Expected nonempty bounded English command')
  root=Path(__file__).parent;cfg=json.loads((root/'active_system.json').read_text(encoding='utf-8'));path=root/cfg['english_order_checkpoint']
  if hashlib.sha256(path.read_bytes()).hexdigest()!=cfg['english_order_sha']:raise ValueError('English order SHA mismatch')
  cp=torch.load(path,weights_only=True,map_location='cpu');module=EnglishVectorOrder();module.load_state_dict(cp['weights']);module.eval()
  signals_path=artifact_path(cfg['vector_operation_signals'],cfg['english_operation_signals_sha'])
  if hashlib.sha256(signals_path.read_bytes()).hexdigest()!=cfg['english_operation_signals_sha']:raise ValueError('Operation signals SHA mismatch')
  with torch.no_grad():prob=module([command])[0].softmax(-1);swap=int(prob.argmax())
  vectors=[first_vector,second_vector];signals=torch.load(signals_path,weights_only=True,map_location='cpu')['vectors'];result=self.vector_reply(signals[3].tolist(),vectors[swap],vectors[1-swap])
  return dict(**result,argument_order='second_minus_first' if swap else 'first_minus_second',order_probabilities=prob.tolist(),command_scope='Explicit difference task; learned order of two supplied vector slots, not full operator inference or unknown-command rejection')

 def direction_relation_reply(self,left,right):
  from vector_direction_relation import VectorDirectionRelation
  root=Path(__file__).parent;cfg=json.loads((root/'active_system.json').read_text(encoding='utf-8'));path=root/cfg['direction_checkpoint']
  if hashlib.sha256(path.read_bytes()).hexdigest()!=cfg['direction_sha']:raise ValueError('Direction checkpoint SHA mismatch')
  cp=torch.load(path,weights_only=True,map_location='cpu');a=torch.tensor(left,dtype=torch.float32).reshape(1,-1);b=torch.tensor(right,dtype=torch.float32).reshape(1,-1)
  if a.shape!=(1,96) or b.shape!=(1,96) or not torch.isfinite(a).all() or not torch.isfinite(b).all():raise ValueError('Expected finite96vectors')
  module=VectorDirectionRelation();module.load_state_dict(cp['weights']);module.eval()
  with torch.no_grad():v=module(a,b)[0];prob=(10*v@cp['relation_target_vectors'].T).softmax(-1)
  return dict(relation_vector=v.tolist(),relation=['positive_similarity','orthogonal','negative_similarity','direction_undefined'][int(prob.argmax())],probabilities=prob.tolist(),scope='Learned numeric direction; trained abs cosine0.1..1, exactorthogonal and zero; near-boundary not established',verified=False)

 def english_vector_action_reply(self,command,left_frame,right_frame,task_context='six_ops'):
  import copy
  if task_context not in ['six_ops','difference_order']:raise ValueError('Choose six_ops or explicit difference_order context')
  first=self.role_frame_reply(left_frame['payloads'],left_frame['roles'],0);second=self.role_frame_reply(right_frame['payloads'],right_frame['roles'],0)
  if task_context=='six_ops':
   interpreted=self.english_command_vector_reply(command,first['vector'],second['vector']);operation=interpreted['operation_vector'];ordering='provided_order';operation_name=interpreted['operation'];probabilities=interpreted['probabilities'];a,b=first['vector'],second['vector']
  else:
   interpreted=self.english_difference_order_reply(command,first['vector'],second['vector']);ordering=interpreted['argument_order'];operation_name='difference';probabilities=interpreted['order_probabilities'];cfg=json.loads((Path(__file__).parent/'active_system.json').read_text(encoding='utf-8'));signalpath=artifact_path(cfg['vector_operation_signals'],cfg['english_operation_signals_sha'])
   if hashlib.sha256(signalpath.read_bytes()).hexdigest()!=cfg['english_operation_signals_sha']:raise ValueError('Operation signals SHA mismatch')
   operation=torch.load(signalpath,weights_only=True,map_location='cpu')['vectors'][3].tolist();a,b=(second['vector'],first['vector']) if ordering=='second_minus_first' else (first['vector'],second['vector'])
  frame=copy.deepcopy(left_frame);frame['payloads'][frame['roles'].index(1)]=operation;selected=self.role_frame_reply(frame['payloads'],frame['roles'],1);result=self.vector_reply(selected['vector'],a,b);length=self.relation_reply(result['vector'],a);direction=self.direction_relation_reply(result['vector'],a)
  operand_length=float(torch.tensor(a,dtype=torch.float32).norm());result_length=float(torch.tensor(result['vector'],dtype=torch.float32).norm());relative_change=(result_length-operand_length)/max(result_length+operand_length,1e-24)
  observations=dict(first_operand_length=operand_length,result_length=result_length,signed_relative_length_change=relative_change,relative_change_definition='(result_length-first_operand_length)/(result_length+first_operand_length), denominator floor1e-24')
  return dict(vector=result['vector'],numeric_observations=observations,operation=operation_name,argument_order=ordering,command_probabilities=probabilities,role_attention=dict(first_object=first['attention'],second_object=second['attention'],operation=selected['attention']),length_to_first_operand=length,direction_to_first_operand=direction,task_context=task_context,relation_status='unverified_estimates_on_operation_outputs',length_relation_contract='Learned category estimate; fine near-equality unsupported; equal_length is not an exact-equality certificate',relation_evaluation_report='TSI_AKCJA_RELACJE_RZECZYWISTE_WYNIKI.json',verified=False,scope='Integrated bounded English commands with explicit roles and task context; approximate NN routing/core; relation boundaries limited')

 def vector_reply(self,operation_vector,left,right):
  if not hasattr(self.language,'operate_vectors'):raise ValueError('This checkpoint has no learned vector output')
  tensors=[torch.tensor(v,dtype=torch.float32).reshape(1,-1) for v in [operation_vector,left,right]]
  if any(v.shape!=(1,96) for v in tensors):raise ValueError('Expected three96-dimensional vectors')
  with torch.no_grad():result=self.language.operate_vectors(*tensors)[0]
  return dict(vector=result.tolist(),output_length=float(result.norm()),scope='learned approximate vector operation; no exact calculator',verified=False)

if __name__=='__main__':
 import argparse
 parser=argparse.ArgumentParser(description='Local active TSI, single Polish instruction and structured facts')
 parser.add_argument('--facts',required=True,help='JSON name/state records:0true1false2unknown')
 parser.add_argument('--instruction',required=True)
 parser.add_argument('--checkpoint',default=None)
 parser.add_argument('--language',choices=['pl','en'],default='pl')
 args=parser.parse_args();result=TSISystem(args.checkpoint).reply(json.loads(args.facts),args.instruction,language=args.language)
 print(json.dumps(result,ensure_ascii=False,indent=2))
