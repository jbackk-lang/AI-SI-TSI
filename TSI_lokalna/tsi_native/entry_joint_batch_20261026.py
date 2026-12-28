"""Batched differentiable entry-memory runtime, including per-row T/F/U readout."""
import torch
from source_role_groups import source_role_groups
from ternary_memory_word import unpack,FIELDS

class EntryJointBatch:
 def __init__(self,runtime):self.runtime=runtime;self.cache={}
 def encoded(self,row):
  key=(row['prompt'],row['decoder_prompt'],row['answer'])
  if key not in self.cache:
   rt=self.runtime;st=rt.encoders._tokenizer;tok=rt.tokenizer;enc=st.encode(row['prompt'])
   source=[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+enc.ids+[st.token_to_id('[ASSISTANT]')]
   prefix=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(row['decoder_prompt']).ids+[tok.token_to_id('[ASSISTANT]')]
   gold=tok.encode(row['answer']).ids+[tok.token_to_id('[EOS]')]
   if len(source)>=rt.encoders.config['context'] or len(prefix)+len(gold)>rt.decoder.config['context']:raise ValueError('Whole training example exceeds context')
   self.cache[key]=(source,source_role_groups(row['prompt'],enc),prefix,gold)
  return self.cache[key]
 def forward(self,rows):
  rt=self.runtime;source=rt.encoders;decoder=rt.decoder;data=[self.encoded(r) for r in rows];b=len(rows)
  device=next(decoder.parameters()).device;sl=max(len(x[0]) for x in data);dl=max(len(x[2])+len(x[3])-1 for x in data)
  x=torch.full((b,sl),source._tokenizer.token_to_id('[PAD]'),dtype=torch.long,device=device);groups=torch.zeros_like(x);ids=torch.full((b,dl),rt.tokenizer.token_to_id('[PAD]'),dtype=torch.long,device=device)
  lengths=torch.tensor([len(d[0]) for d in data],device=device)
  for i,(s,g,p,gold) in enumerate(data):
   x[i,:len(s)]=torch.tensor(s,device=device);groups[i,:len(g)]=torch.tensor(g,device=device);ids[i,:len(p)+len(gold)-1]=torch.tensor(p+gold[:-1],device=device)
  # Explicit task scope is handled per row while retaining one encoder graph.
  first=source.cores[0].represent(x,lengths,groups)[1];second=source.cores[1].represent(x,lengths,groups)[1];raw_memory=torch.cat((first,second),1)
  from entry_memory_runtime import condition_entry_memory
  memories=[]
  for i,row in enumerate(rows):
   # Slice to the real row length: entry coverage and paired core ordering must
   # match the common padded memory shape used by cross-attention.
   length=int(lengths[i]);individual=torch.cat((first[i:i+1,:length],second[i:i+1,:length]),1)
   m=condition_entry_memory(rt,x[i:i+1,:length],lengths[i:i+1],individual,evidence_scope=row.get('evidence_scope',False))
   m1,m2=m[:,:length],m[:,length:];padding=sl-length
   if padding:
    m1=torch.nn.functional.pad(m1,(0,0,0,padding));m2=torch.nn.functional.pad(m2,(0,0,0,padding))
   memories.append(torch.cat((m1,m2),1))
  memory=torch.cat(memories)
  valid=(torch.arange(sl,device=device)[None]>=2)&(torch.arange(sl,device=device)[None]<lengths[:,None]-1);pad=~torch.cat((valid,valid),1)
  conditioned=[]
  for i,row in enumerate(rows):
   m=memory[i:i+1]
   if row.get('word') is not None and not row.get('withheld'):m=decoder.condition_memory(m,row['word'],groups[i:i+1],pad[i:i+1])
   conditioned.append(m)
  memory=torch.cat(conditioned)
  if torch.is_grad_enabled() and any(p.requires_grad for p in source.parameters()):assert memory.requires_grad and memory.grad_fn is not None
  h=decoder.encode(ids,memory,pad);z=decoder.output(h);out=[]
  for i,(row,(_,_,prefix,gold)) in enumerate(zip(rows,data)):
   logits=z[i];word=row.get('word')
   if word is not None:
    status=unpack(word)
    if not all(getattr(status,field)=='T' for field in FIELDS):
     features=decoder.role_features(word,h).view(1,-1).expand(h.shape[1],-1);logits=logits+decoder.status_logits(h[i],features)
   start=len(prefix)-1;out.append((logits[start:start+len(gold)],torch.tensor(gold,device=device)))
  return out

 def alignment_loss(self,rows,last_layers=4):
  """Training-only source-token supervision for literal extraction exercises."""
  from source_spans import SOURCE_PATTERN
  attention=self.runtime.decoder.cross_attention_weights
  if not attention:raise ValueError('Capture attention before computing alignment')
  layers=attention[-last_layers:];source_width=layers[0].shape[-1]//2;losses=[];aligned=0
  for ri,row in enumerate(rows):
   if row.get('task_type')!='exact_source_extraction':continue
   answer=row['answer'];start=None
   for match in SOURCE_PATTERN.finditer(row['prompt']):
    at=match[2].find(answer)
    if at>=0:start=match.start(2)+at;break
   if start is None:raise ValueError('Extraction target missing from declared source')
   src=self.runtime.encoders._tokenizer.encode(row['prompt']);target=self.runtime.tokenizer.encode(answer);prefix=self.encoded(row)[2]
   for ti,(a,b) in enumerate(target.offsets):
    if a==b:continue
    positions=[i+2 for i,(c,d) in enumerate(src.offsets) if d>start+a and c<start+b]
    if not positions:raise ValueError('No encoder token matches extraction target')
    positions=positions+[p+source_width for p in positions];query=len(prefix)-1+ti
    for layer in layers:losses.append(-layer[ri,query,positions].sum().clamp_min(1e-8).log())
    aligned+=1
  if not losses:return next(self.runtime.decoder.parameters()).sum()*0,0
  return torch.stack(losses).mean(),aligned
