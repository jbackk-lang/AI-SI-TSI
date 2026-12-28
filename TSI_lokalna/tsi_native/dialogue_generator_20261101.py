"""Autoregressive assistant answers using TSI's existing encoder/decoder/output."""
import math,copy
import torch
from torch.nn import functional as F
from tsi_rebuild_20261028.core import PAD,BOS,EOS,SEP,encode,decode
from context_span_reader_20261101 import load_student

def enlarge_context(parent,size=512):
 old=parent['config']['max_context']
 if size<=old:return parent
 config={**parent['config'],'max_context':size}
 # Preserve every existing position and relative displacement exactly.
 seed={**parent,'config':config};original={**parent['weights'],**parent['context_reader_weights']}
 from context_span_reader_20261101 import ContextSpanTSI
 width=original['context_reader.lexical.weight'].shape[1]
 expanded=ContextSpanTSI(lexical_matrix=True,lexical_width=width,dialogue_output='dialogue_output.weight' in original,**config).state_dict()
 changed={}
 for name,value in original.items():
  if name in ('source_position.weight','answer_position.weight'):
   expanded[name][:old]=value;changed[name]=('prefix',old)
  elif name=='relative_copy_bias':
   expanded[name].zero_();offset=size-old;expanded[name][offset:offset+len(value)]=value;changed[name]=('center',offset)
  else:expanded[name]=value
 optimizer=copy.deepcopy(parent['optimizer'])
 for group in optimizer['param_groups']:
  for name,identifier in zip(group['parameter_names'],group['params']):
   if name not in changed or identifier not in optimizer['state']:continue
   mode,offset=changed[name]
   for key in ('exp_avg','exp_avg_sq','max_exp_avg_sq'):
    if key not in optimizer['state'][identifier]:continue
    before=optimizer['state'][identifier][key];after=torch.zeros_like(expanded[name])
    if mode=='prefix':after[:len(before)]=before
    else:after[offset:offset+len(before)]=before
    optimizer['state'][identifier][key]=after
 return {**parent,'config':config,'optimizer':optimizer,
  'weights':{k:v for k,v in expanded.items() if not k.startswith('context_reader.')},
  'context_reader_weights':{k:v for k,v in expanded.items() if k.startswith('context_reader.')},
  'dialogue_context_migration':dict(previous=old,current=size,old_positions_preserved=True),
  'dialogue_generator_version':'autoregressive-shared-output/1'}

def pack(rows,device):
 sources=[[BOS]+encode(r['source'])+[SEP] for r in rows]
 answers=[encode(r['answer'])+[EOS] for r in rows]
 s=torch.full((len(rows),max(map(len,sources))),PAD,dtype=torch.long,device=device)
 p=torch.full((len(rows),max(map(len,answers))),PAD,dtype=torch.long,device=device)
 t=torch.full_like(p,-100)
 for i,(source,answer) in enumerate(zip(sources,answers)):
  s[i,:len(source)]=torch.tensor(source,device=device)
  p[i,:len(answer)]=torch.tensor([BOS]+answer[:-1],device=device)
  t[i,:len(answer)]=torch.tensor(answer,device=device)
 return s,p,t

def logits(model,source,prefix):
 memory,padding=encode_dialogue(model,source)
 positions=torch.arange(prefix.shape[1],device=source.device)
 h=model.embedding(prefix)*math.sqrt(model.config['width'])+model.answer_position(positions)
 causal=torch.ones(prefix.shape[1],prefix.shape[1],dtype=torch.bool,device=source.device).triu(1)
 attention=[];handles=[]
 if hasattr(model,'dialogue_copy_gate'):
  layer=model.decoder.layers[-1].multihead_attn
  def options(module,args,kwargs):return args,{**kwargs,'need_weights':True,'average_attn_weights':False}
  def capture(module,args,output):attention.append(output[1])
  handles=[layer.register_forward_pre_hook(options,with_kwargs=True),layer.register_forward_hook(capture)]
 try:h=model.decoder(h,memory,tgt_mask=causal,tgt_key_padding_mask=prefix==PAD,memory_key_padding_mask=padding)
 finally:
  for handle in handles:handle.remove()
 if attention:
  from dialogue_pointer_20261101 import readout
  return readout(model,h,source,attention[0])
 return (model.dialogue_output if hasattr(model,'dialogue_output') else model.output)(h)

def encode_dialogue(model,source):
 if model.config.get('dialogue_conditioned'):
  return model.encode_conditioned(source,features=model.lexical_features.dialogue_matrix(source))
 return model.encode_source(source)

def loss(model,rows):
 s,p,t=pack(rows,next(model.parameters()).device)
 if max(s.shape[1],p.shape[1])>model.config['max_context']:raise ValueError('Complete dialogue exceeds context; never truncate')
 return F.cross_entropy(logits(model,s,p).transpose(1,2),t,ignore_index=-100)

@torch.no_grad()
def generate(model,sources,max_tokens=384):
 from tsi_rebuild_20261028.incremental import DecoderCache
 model.eval();device=next(model.parameters()).device
 rows=[[BOS]+encode(s)+[SEP] for s in sources]
 if max(map(len,rows))>model.config['max_context']:raise ValueError('Dialogue input exceeds context')
 source=torch.full((len(rows),max(map(len,rows))),PAD,dtype=torch.long,device=device)
 for i,row in enumerate(rows):source[i,:len(row)]=torch.tensor(row,device=device)
 memory,padding=encode_dialogue(model,source)
 if hasattr(model,'dialogue_copy_gate'):
  from dialogue_pointer_20261101 import PointerDecoderCache
  cache=PointerDecoderCache(model,memory,padding)
 else:cache=DecoderCache(model,memory,padding)
 token=torch.full((len(rows),1),BOS,dtype=torch.long,device=device)
 outputs=[[] for _ in rows];done=[False]*len(rows)
 for index in range(min(max_tokens,model.config['max_context'])):
  hidden=cache.step(token,index)
  if hasattr(model,'dialogue_copy_gate'):
   from dialogue_pointer_20261101 import readout
   scores=readout(model,hidden,source,cache.last_cross_attention).squeeze(1)
  else:scores=(model.dialogue_output if hasattr(model,'dialogue_output') else model.output)(hidden).squeeze(1)
  scores[:,[PAD,BOS,SEP]]=-torch.inf
  token=scores.argmax(-1)[:,None]
  for i,value in enumerate(token[:,0].tolist()):
   if done[i]:continue
   if value==EOS:done[i]=True
   else:outputs[i].append(value)
  if all(done):break
 result=[]
 for tokens,finished in zip(outputs,done):
  raw=bytes(t-4 for t in tokens)
  try:raw.decode('utf-8');valid=True
  except UnicodeDecodeError:valid=False
  result.append(dict(text=decode(tokens),termination='model_eos' if finished else 'token_budget',
    utf8_valid=valid,emitted_tokens=len(tokens),answer_substitution=False))
 return result

def assess(model,rows):
 with torch.random.fork_rng(devices=list(range(torch.cuda.device_count()))):
  model.eval()
  with torch.no_grad():ce=float(loss(model,rows))
  outputs=[]
  for offset in range(0,len(rows),3):
   subset=rows[offset:offset+3]
   for row,out in zip(subset,generate(model,[r['source'] for r in subset])):
    outputs.append(dict(source=row['source'],reference=row['answer'],**out))
 return dict(reference_token_loss=ce,outputs=outputs,free_generation=True,
  references_sent_to_generation=False,exact_match_is_not_conversation_quality=True)
