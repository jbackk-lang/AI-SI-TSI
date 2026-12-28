"""Experimental autoregressive generators with a quantum or classical reservoir.

No transformer decoder is called. Frozen TSI encoders condition the initial
reservoir state; every input/generated token evolves that state. A trained
neural readout chooses unrestricted vocabulary tokens from its observables.
"""
import math,time,torch
from torch import nn
from quantum_reservoir_probe import single,ry,rz,cnot
from source_role_groups import source_role_groups

class TokenReadout(nn.Module):
 def __init__(self,features,vocab,width=512):
  super().__init__();self.hidden=nn.Linear(features,width);self.output=nn.Linear(width,vocab)
 def forward(self,x):return self.output(torch.nn.functional.gelu(self.hidden(x)))

class Reservoirs:
 def __init__(self,bundle):
  self.b=bundle;self.n=bundle['qubits'];self.width=2**self.n-1+2*self.n
  basis=torch.arange(2**self.n);self.signs=torch.stack([1-2*(sum(((basis>>bit)&1) for bit in range(self.n) if mask&(1<<bit))%2) for mask in range(1,2**self.n)]).double()
  self.H=torch.tensor([[1.,1.],[1.,-1.]],dtype=torch.complex128)/math.sqrt(2)
  self.X=torch.tensor([[0,1],[1,0]],dtype=torch.complex128);self.Y=torch.tensor([[0,-1j],[1j,0]],dtype=torch.complex128)
  angles=bundle['token_angles'];phase=bundle['phases']
  self.ry_gates=ry(angles[:,:self.n]+phase[:,0]);self.rz_gates=rz(angles[:,self.n:]+phase[:,1])
 def angles(self,condition):
  b=self.b;z=(condition.double()-b['condition_mean'])/b['condition_scale'];small=(z@b['condition_pca'].T-b['condition_small_mean'])/b['condition_small_scale']
  return math.pi*torch.tanh(small/2)
 def initialize(self,condition,kind):
  angle=self.angles(condition)
  if kind=='classical':return torch.tanh(angle@self.b['classical_input'])
  state=torch.zeros(1,2**self.n,dtype=torch.complex128);state[:,0]=1
  for wire in range(self.n):
   state=single(state,self.H,wire,self.n);state=single(state,ry(angle[wire]),wire,self.n);state=single(state,rz(angle[wire+self.n]),wire,self.n)
  return state
 def step(self,state,token,kind):
  if kind=='classical':
   proposal=torch.tanh(self.b['token_angles'][token]@self.b['classical_input']+state@self.b['classical_recurrent'])
   return .5*state+.5*proposal
  for wire in range(self.n):
   state=single(state,self.ry_gates[token,wire],wire,self.n);state=single(state,self.rz_gates[token,wire],wire,self.n)
  for wire in range(self.n):state=cnot(state,wire,(wire+1)%self.n,self.n)
  return state
 def observe(self,state,kind):
  if kind=='classical':return state.float()
  probability=state.abs().square();z=(probability@self.signs.T)[0]
  extra=[(state.conj()*single(state,operator,wire,self.n)).sum().real for operator in (self.X,self.Y) for wire in range(self.n)]
  return torch.cat((z,torch.stack(extra))).float()
 def prefix(self,condition,tokens,kind):
  state=self.initialize(condition,kind)
  for token in tokens:state=self.step(state,token,kind)
  return state

 def verify(self):
  state=torch.zeros(1,2**self.n,dtype=torch.complex128);state[:,0]=1
  zero=self.observe(state,'quantum');torch.testing.assert_close(zero[:2**self.n-1],torch.ones(2**self.n-1),rtol=0,atol=1e-6)
  for wire in range(self.n):state=single(state,self.H,wire,self.n)
  plus=self.observe(state,'quantum');torch.testing.assert_close(plus[:2**self.n-1],torch.zeros(2**self.n-1),rtol=0,atol=1e-6)
  torch.testing.assert_close(plus[2**self.n-1:2**self.n-1+self.n],torch.ones(self.n),rtol=0,atol=1e-6)
  for token in (0,1,7,12):state=self.step(state,token,'quantum')
  torch.testing.assert_close(state.abs().square().sum(),torch.tensor(1.,dtype=torch.float64),rtol=0,atol=1e-11)
  return dict(ground_z=True,plus_z_zero=True,plus_x_one=True,evolution_normalized=True,qubits=self.n,features=self.width)

@torch.no_grad()
def encoder_condition(source,text):
 tok=source._tokenizer;enc=tok.encode(text);ids=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+enc.ids+[tok.token_to_id('[ASSISTANT]')]
 if len(ids)>=source.config['context']:raise ValueError('Encoder context overflow')
 x=torch.tensor([ids]);p=torch.tensor([len(ids)]);g=torch.tensor([source_role_groups(text,enc)])
 memory=torch.cat([core.represent(x,p,g)[1][:,2:-1] for core in source.cores],1)
 return memory[0].mean(0)

class ReservoirGenerator:
 def __init__(self,source,tokenizer,bundle,kind):
  if kind not in ('classical','quantum'):raise ValueError('Unknown reservoir')
  self.source=source;self.tokenizer=tokenizer;self.kind=kind;self.b=bundle;self.reservoir=Reservoirs(bundle)
  self.readout=TokenReadout(self.reservoir.width,tokenizer.get_vocab_size(),bundle['readout_width'])
  self.readout.load_state_dict(bundle['readouts'][kind]['weights']);self.readout.eval().requires_grad_(False)
 @torch.inference_mode()
 def answer(self,text,max_new_tokens=96):
  start=time.perf_counter();tok=self.tokenizer;b=self.b['readouts'][self.kind];condition=encoder_condition(self.source,text)
  prefix=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(text).ids+[tok.token_to_id('[ASSISTANT]')]
  state=self.reservoir.prefix(condition,prefix,self.kind);output=[];eos=tok.token_to_id('[EOS]');ended=False
  for _ in range(max_new_tokens):
   feature=self.reservoir.observe(state,self.kind);logits=self.readout((feature-b['feature_mean'])/b['feature_scale']);token=int(logits.argmax())
   if token==eos:ended=True;break
   output.append(token);state=self.reservoir.step(state,token,self.kind)
  return dict(text=tok.decode(output),ended_with_eos=ended,truncated=not ended,generated_tokens=len(output),ms=(time.perf_counter()-start)*1000,kind=self.kind,original_transformer_decoder_called=False)
