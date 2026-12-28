"""Opt-in integration of packed memory into the actual research TSI reply path."""
from copy import deepcopy
from unified_conversation import UnifiedConversation
from packed_conversation_memory import encode,decode,freeze,preserve_states
from timdr_language import digest
from ternary_memory_word import pack

class PackedMemoryConversation(UnifiedConversation):
 def reply(self,text,state=None,max_new_tokens=160):
  original=deepcopy(state) if state is not None else None
  old_frames=[];old_states=[];snapshot=None
  if original is not None and 'packed_relational_memory' in original:
   if original.get('relational'):raise ValueError('Two competing relational memory stores')
   snapshot=freeze(original['packed_relational_memory']);old_frames,old_states=snapshot.restore()
   original['relational']=deepcopy(old_frames)
  elif original is not None:
   old_frames=deepcopy(original.get('relational',[]))
   seed=encode(old_frames);snapshot=freeze(seed);old_frames,old_states=snapshot.restore()
  # The generator reads a restored, independent snapshot for the whole answer.
  truth_capable=callable(getattr(getattr(self.runtime,'decoder',None),'condition_memory',None))
  word=pack(0,old_states[0]) if truth_capable and self.meaning is None and len(old_frames)==1 else None
  response,updated=super().reply(text,original,max_new_tokens,memory_word=word)
  frames=updated.pop('relational',[])
  statuses=preserve_states(old_frames,old_states,frames)
  packed=encode(frames,statuses);decode(packed)
  updated['packed_relational_memory']=packed
  response['unified_conversation']['packed_memory']=dict(schema=packed['schema'],entries=len(frames),pages=(len(frames)+251)//252,
   truth_conditioning_requested=word is not None,truth_conditioning_used=response['unified_conversation']['generation'].get('ternary_memory_input',False),
   role_metadata_bytes=2*len(frames),value_quantization=False,truth_inferred_from_packing=False,
   input_snapshot_sha256=snapshot.checksum if snapshot else None,output_snapshot_sha256=packed['sha256'],snapshot_held_until_answer_end=True)
  response['unified_conversation']['state_sha256']=digest(updated)
  return response,updated
