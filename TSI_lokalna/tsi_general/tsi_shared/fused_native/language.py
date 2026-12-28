import string,torch
from torch import nn
CHARACTERS=''.join(dict.fromkeys(string.ascii_letters+string.digits+string.punctuation+' '+'ąćęłńóśźżĄĆĘŁŃÓŚŹŻ'))
VOCABULARY={c:i+1 for i,c in enumerate(CHARACTERS)}
LANGUAGE_OPERATORS=['NOT','AND','OR','XOR','IMPLIES','EQUIV','READ']
class InstructionBridge(nn.Module):
 def __init__(self,hidden_width=64):
  super().__init__();self.hidden_width=hidden_width;self.embedding=nn.Embedding(len(VOCABULARY)+1,32,padding_idx=0);self.encoder=nn.GRU(32,hidden_width,batch_first=True,bidirectional=True)
  self.operator=nn.Linear(2*hidden_width,7);self.arguments=nn.Linear(2*hidden_width,4)
 def forward(self,tokens):
  lengths=tokens.ne(0).sum(-1);packed=nn.utils.rnn.pack_padded_sequence(self.embedding(tokens),lengths.cpu(),batch_first=True,enforce_sorted=False)
  output,hidden=self.encoder(packed);output,_=nn.utils.rnn.pad_packed_sequence(output,batch_first=True,total_length=tokens.shape[1])
  operator=self.operator(torch.cat([hidden[-2],hidden[-1]],-1));spans=self.arguments(output).transpose(1,2).masked_fill(tokens.eq(0).unsqueeze(1),-1e4)
  return operator,spans
def encode_sentences(texts):
 if any(not t or len(t)>160 for t in texts):raise ValueError('Instruction outside trained length contract')
 tokens=torch.zeros(len(texts),max(map(len,texts)),dtype=torch.long)
 for i,t in enumerate(texts):tokens[i,:len(t)]=torch.tensor([VOCABULARY[c] for c in t])
 return tokens
def interpret(model,text):
 with torch.inference_mode():operator,spans=model(encode_sentences([text]));op=int(operator.argmax(-1));indices=spans[0].argmax(-1).tolist()
 arguments=[]
 # Unary operations use only the first operand; an unused second span
 # must not reject an otherwise valid instruction.
 arity=1 if LANGUAGE_OPERATORS[op] in ['READ','NOT'] else 2
 for start,end in [indices[:2],indices[2:]][:arity]:
  if end<start:raise ValueError('Uncertain argument boundaries')
  arguments.append(text[start:end+1])
 return dict(operator=LANGUAGE_OPERATORS[op],arguments=arguments,scope='learned single-operation instruction; nested natural language not trained')
