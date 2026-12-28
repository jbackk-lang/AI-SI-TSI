"""Learned presence/start/end on TSI's shared encoder; neural plan readout."""
import torch,math
from torch import nn
from tsi_rebuild_20261028.core import TSIRebuilt,encode,BOS,SEP,PAD,EOS
from tsi_rebuild_20261028.plan_decoder import prepare

class ContextSpanTSI(TSIRebuilt):
 def __init__(self,lexical_matrix=False,lexical_width=9,dialogue_output=False,dialogue_conditioned=False,dialogue_pointer=False,semantic_dictionary=False,ffn_capacity_multiplier=1,**config):
  super().__init__(**config)
  if not isinstance(ffn_capacity_multiplier,int) or not 1<=ffn_capacity_multiplier<=8:raise ValueError('Invalid FFN capacity multiplier')
  if ffn_capacity_multiplier!=1:self.config['ffn_capacity_multiplier']=ffn_capacity_multiplier
  if semantic_dictionary:self.config['semantic_dictionary']=True
  if dialogue_conditioned:self.config['dialogue_conditioned']=True
  width=config['width']
  if dialogue_output:
   self.dialogue_output=nn.Linear(width,260)
   nn.init.normal_(self.dialogue_output.weight,std=.02);nn.init.zeros_(self.dialogue_output.bias)
  if dialogue_pointer:
   self.config['dialogue_pointer']=True
   self.dialogue_copy_gate=nn.Linear(width,1)
   nn.init.zeros_(self.dialogue_copy_gate.weight);nn.init.constant_(self.dialogue_copy_gate.bias,-2.)
  self.context_reader=nn.ModuleDict({name:nn.Linear(width,1) for name in ('start','end','present')})
  self.lexical_matrix=lexical_matrix;self.disable_lexical_features=False
  if lexical_matrix:
   from source_lexical_features_20261101 import LexicalFeatures
   self.lexical_features=LexicalFeatures(lexical_width)
   self.context_reader['lexical']=nn.Linear(self.lexical_features.width,width,bias=False)
   if semantic_dictionary:
    from dictionary_semantics_20261102 import DIMENSIONS
    self.context_reader['semantic']=nn.Linear(DIMENSIONS,width,bias=False)
    nn.init.zeros_(self.context_reader['semantic'].weight)
   self.context_reader['bridge']=nn.TransformerEncoderLayer(width,config['heads'],config.get('ff_width') or 4*width,0.,batch_first=True,norm_first=True)
  if ffn_capacity_multiplier!=1:
   # Attention width and existing routes remain intact. All feed-forward
   # blocks, including TIMDR and the dictionary bridge, gain hidden neurons.
   for module in list(self.modules()):
    if hasattr(module,'linear1') and hasattr(module,'linear2') and isinstance(module.linear1,nn.Linear) and isinstance(module.linear2,nn.Linear):
     first,second=module.linear1,module.linear2
     hidden=first.out_features*ffn_capacity_multiplier
     module.linear1=nn.Linear(first.in_features,hidden,bias=first.bias is not None)
     module.linear2=nn.Linear(hidden,second.out_features,bias=second.bias is not None)
 def context_scores(self,source,start_mask,end_mask):
  memory,padding=self.encode_conditioned(source)
  last=(~padding).sum(1)-1
  present=self.context_reader['present'](memory[torch.arange(len(source),device=source.device),last]).squeeze(-1)
  start=self.context_reader['start'](memory).squeeze(-1).masked_fill(~start_mask,-1e4)
  end=self.context_reader['end'](memory).squeeze(-1).masked_fill(~end_mask,-1e4)
  return start,end,present
 def encode_conditioned(self,source,features=None):
  if not self.lexical_matrix:memory,padding=self.encode_source(source)
  else:
   if features is None:features=self.lexical_features.matrix(source)
   if self.disable_lexical_features:features.zero_()
   elif self.training:
    # Learn from either exact spelling or dictionary lemmas; do not make
    # identical training spellings the only usable input channel.
    channels=torch.randint(0,4,(len(source),),device=source.device)
    features[channels==1,:,2]=0.;features[channels==2,:,3]=0.
   lexical=self.context_reader['lexical'](features)
   if self.config.get('semantic_dictionary'):
    semantic=self.lexical_features.semantic_matrix(source)
    if self.disable_lexical_features:semantic.zero_()
    lexical=lexical+self.context_reader['semantic'](semantic)
   padding=source==PAD
   h=self.embedding(source)*math.sqrt(self.config['width'])+self.source_position(torch.arange(source.shape[1],device=source.device))
   memory=self.encoder(h+lexical*math.sqrt(self.config['width']),src_key_padding_mask=padding)
   if self.timdr is not None:memory=memory+.2*self.timdr_gate.tanh()*self.timdr(memory,src_key_padding_mask=padding)
   memory=self.memory_norm(memory)+lexical
   memory=memory+.1*(self.context_reader['bridge'](memory,src_key_padding_mask=padding)-memory)
  return memory,padding

def load_student(snapshot,device='cpu',upgrade_lexical=False,upgrade_relations=False,upgrade_dialogue_output=False,upgrade_dialogue_pointer=False,upgrade_semantics=False):
 existing=any(k.startswith('context_reader.lexical.') for k in snapshot.get('context_reader_weights',{}))
 width=snapshot.get('context_reader_weights',{}).get('context_reader.lexical.weight')
 lexical_width=max(13,width.shape[1] if width is not None else 0) if upgrade_relations else width.shape[1] if width is not None else 9
 has_dialogue='dialogue_output.weight' in snapshot['weights']
 config={**snapshot['config']}
 if upgrade_semantics:config['semantic_dictionary']=True
 if upgrade_dialogue_pointer:config['dialogue_pointer']=True
 model=ContextSpanTSI(lexical_matrix=existing or upgrade_lexical or upgrade_relations,lexical_width=lexical_width,dialogue_output=has_dialogue or upgrade_dialogue_output,**config)
 states={**snapshot['weights'],**snapshot.get('context_reader_weights',{})}
 if upgrade_relations and width is not None and width.shape[1]<13:
  expanded=torch.zeros((width.shape[0],13),dtype=width.dtype,device=width.device)
  expanded[:,:width.shape[1]]=width;states['context_reader.lexical.weight']=expanded
 missing=model.load_state_dict(states,strict=bool(snapshot.get('context_reader_weights')) and not (upgrade_lexical and not existing) and not (upgrade_dialogue_output and not has_dialogue) and not (upgrade_dialogue_pointer and 'dialogue_copy_gate.weight' not in states) and not (upgrade_semantics and 'context_reader.semantic.weight' not in states))
 if missing.unexpected_keys or any(not k.startswith(('context_reader.','dialogue_output.','dialogue_copy_gate.')) for k in missing.missing_keys):raise ValueError(missing)
 return model.to(device)

def pack_source(texts,device):
 wires=[[BOS]+encode(text)+[SEP] for text in texts]
 source=torch.full((len(texts),max(map(len,wires))),PAD,dtype=torch.long,device=device)
 sm=torch.zeros_like(source,dtype=torch.bool);em=sm.clone()
 for i,(text,wire) in enumerate(zip(texts,wires)):
  raw=text.encode();stop=raw.rindex(b'\n')
  source[i,:len(wire)]=torch.tensor(wire,device=device)
  # Metadata and the question are never legal answer spans. UTF-8 boundaries
  # prevent a learned byte pointer from emitting broken Polish characters.
  for j in range(5,stop):
   sm[i,j+1]=(raw[j]&0xC0)!=0x80
   em[i,j+1]=j+1==stop or (raw[j+1]&0xC0)!=0x80
 return source,sm,em

def pack_context(rows,device):
 source,sm,em=pack_source([r['text'] for r in rows],device)
 positive=torch.tensor([r['answer_present'] for r in rows],device=device,dtype=torch.bool)
 starts=torch.tensor([r['start'] for r in rows],device=device)
 ends=torch.tensor([r['start']+len(r['answer'].encode())-1 for r in rows],device=device)
 return source,sm,em,positive,starts,ends

@torch.no_grad()
def predict(model,texts,threshold=.5):
 model.eval();device=next(model.parameters()).device;outputs=[]
 for offset in range(0,len(texts),8):
  batch=texts[offset:offset+8];s,sm,em=pack_source(batch,device)
  a,b,p=model.context_scores(s,sm,em);probabilities=p.sigmoid()
  length=s.shape[1];positions=torch.arange(length,device=device)
  valid=positions[None,:]>=positions[:,None]
  joint=(a[:,:,None]+b[:,None,:]).masked_fill(~valid[None,:,:],-1e4)
  indices=joint.flatten(1).argmax(-1)
  for i,text in enumerate(batch):
   probability=float(probabilities[i]);start=int(indices[i]//length);end=int(indices[i]%length)
   if probability<threshold:
    answer='BRAK';out=dict(text='',status='not_found',answer_path='learned_source_presence')
   else:
    raw=encode(text);matrix=[(0,k-1) for k in range(start,end+1)]+[(2,EOS)]
    plan=prepare(torch.tensor(raw),torch.tensor(matrix),max_context=model.config['max_context'])
    out=model.generate_plan([plan],hint_strength=0.)[0];answer=out['text']
    selected=bytes(raw[k-1]-4 for k in range(start,end+1)).decode('utf-8')
    out=dict(out,status='read' if out['plan_complete'] and out['utf8_valid'] and answer==selected else 'read_error',
             selected_source_text=selected,answer_path='learned_span_then_neural_plan')
   outputs.append(dict(input=text,answer=answer,present_probability=probability,start=start,end=end,**out))
 return outputs

def read_source(model,question,context):
 if not isinstance(question,str) or not isinstance(context,str) or not question.strip() or not context.strip():
  return dict(status='needs_data',text='')
 question=' '.join(question.split()).rstrip(' ?')
 text='BRAK|'+context+'\n'+question+'?'
 if len(text.encode())+3>model.config['max_context']:
  return dict(status='needs_windowing',text='',truncated=False)
 return predict(model,[text])[0]

def assess(model,rows,threshold=.5):
 generated=predict(model,[r['text'] for r in rows],threshold)
 outputs=[dict(**out,expected=r['answer'],answer_present=r['answer_present'],topic=r['topic'],
    exact=out['answer']==r['answer'] and out['status'] in ('read','not_found')) for r,out in zip(rows,generated)]
 return dict(exact=sum(r['exact'] for r in outputs),total=len(outputs),
     supported=dict(exact=sum(r['exact'] for r in outputs if r['answer_present']),total=sum(r['answer_present'] for r in outputs)),
     missing=dict(exact=sum(r['exact'] for r in outputs if not r['answer_present']),total=sum(not r['answer_present'] for r in outputs)),
     outputs=outputs,threshold=threshold,teacher_span_at_inference=False,answer_substitution=False)
