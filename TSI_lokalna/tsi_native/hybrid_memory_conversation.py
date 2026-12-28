"""Opt-in neural generation from a durable truth snapshot and working traces."""
import hashlib,threading,time,torch
from adaptive_conversation_context import build_prompt
from unified_conversation import fresh_state
from source_role_groups import source_role_groups
from ternary_memory_word import pack

class HybridMemoryConversation:
 def __init__(self,runtime,bridge,workspace,guard=None):
  self.runtime=runtime;self.bridge=bridge;self.workspace=workspace;self.guard=guard;self.lock=threading.RLock()
  if workspace.width!=runtime.decoder.context_width:raise ValueError('Working memory width differs from decoder context')
  fingerprint=hashlib.sha256()
  for key,value in runtime.encoders.state_dict().items():
   fingerprint.update(key.encode());fingerprint.update(value.detach().cpu().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes())
  self.encoder_revision=fingerprint.hexdigest()
 @torch.inference_mode()
 def vectorize(self,text):
  source=self.runtime.encoders;tok=source._tokenizer;prompt='Źródło [S2]: '+text;enc=tok.encode(prompt)
  ids=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+enc.ids+[tok.token_to_id('[ASSISTANT]')]
  if len(ids)>=source.config['context']:raise ValueError('Memory source exceeds encoder context; split the document first')
  device=next(source.parameters()).device;groups=torch.tensor([source_role_groups(prompt,enc)],device=device);x=torch.tensor([ids],device=device);n=torch.tensor([len(ids)],device=device)
  previous=source.coupling_enabled;source.coupling_enabled=False
  try:return torch.stack([c.represent(x,n,groups)[1][0,groups[0]==2].mean(0) for c in source.cores]).mean(0).clone()
  finally:source.coupling_enabled=previous
 def reply(self,text,profile,topic,max_new_tokens=64,use_recurrent=True):
  if not isinstance(text,str) or not text.strip():raise ValueError('Empty question')
  # The same lock used by runtime.answer protects hooks and encoder access.
  with self.lock,self.runtime.lock:
   self.runtime.encoders.eval();self.runtime.decoder.eval();started=time.monotonic()
   snapshot=self.bridge.snapshot(profile,topic);view=self.workspace.prepare(snapshot,self.vectorize,self.encoder_revision)
   state=fresh_state();state['relational']=[{'source':f['source']} for f in view['frames']]
   prompt,budget=build_prompt(state,text,'relation',self.runtime.tokenizer)
   kwargs={}
   if len(view['records'])==1 and callable(getattr(self.runtime.decoder,'condition_memory',None)):
    word=pack(0,view['statuses'][0])
    if view['frames']:kwargs['memory_word']=word
    elif getattr(self.runtime.decoder,'readout_uses_memory_word',False):kwargs['readout_word']=word
   if getattr(self.runtime,'conversation_current_query',False):kwargs['decoder_text']=prompt
   tokens=view['tokens'];frozen=tokens.clone();steps=[0];handle=None
   def inject(module,args,extra):
    x,memory,padding=args
    if not torch.equal(tokens,frozen):raise ValueError('Working snapshot changed during an answer')
    steps[0]+=1
    return (x,torch.cat([memory,tokens.to(memory)],1),torch.cat([padding,torch.zeros(1,tokens.shape[1],device=padding.device,dtype=torch.bool)],1)),extra
   if use_recurrent and tokens.shape[1]:handle=self.runtime.decoder.register_forward_pre_hook(inject,with_kwargs=True)
   try:result=self.runtime.answer(prompt,max_new_tokens=max_new_tokens,**kwargs)
   finally:
    if handle:handle.remove()
   if self.guard:self.guard.verify()
   return dict(answer=result['text'],generation=result,memory=dict(snapshot_sha256=snapshot.checksum,
    selected_sources=[f['source'] for f in view['frames']],confirmed=len(view['frames']),total=len(view['records']),
    states=view['statuses'],invalidated=view['invalidated'],reset=view['reset'],observations_applied=view['observations_applied'],
    recurrent_tokens=int(tokens.shape[1]) if use_recurrent else 0,injected_steps=steps[0],
    frozen_until_answer_end=True,answer_saved_as_fact=False,topic=topic,profile=profile,context=budget,
    elapsed_seconds=round(time.monotonic()-started,3)))
