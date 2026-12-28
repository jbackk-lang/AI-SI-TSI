"""Trainable causal language readout on both preserved core representations."""
import torch
from torch import nn
from native_generator import Block
class DialogueReadout(nn.Module):
    def __init__(self,width,vocab,initial_output):
        super().__init__()
        self.blocks=nn.Sequential(Block(width,4),Block(width,4))
        self.norm=nn.LayerNorm(width)
        self.output=nn.Linear(width,vocab,bias=True)
        with torch.no_grad():
            self.output.weight.copy_(initial_output);self.output.bias.zero_()
    def forward(self,h):return self.output(self.norm(self.blocks(h)))

@torch.inference_mode()
def hidden(model,x,prefix,g):
    # Frozen shared representation includes the causal activation bridge.
    return model.cores[1].represent(x,prefix,g)[1]

@torch.inference_mode()
def answer(model,readout,prompt,budget=90):
    tok=model._tokenizer
    bos,user,assistant,eos=[tok.token_to_id(s) for s in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
    ids=[bos,user]+tok.encode(prompt).ids+[assistant];p=len(ids);result=[]
    if p>=model.config['context']:raise ValueError('Context overflow')
    model.eval();readout.eval()
    for _ in range(min(budget,model.config['context']-p)):
        x=torch.tensor([ids]);g=torch.zeros_like(x)
        h=hidden(model,x,torch.tensor([p]),g)
        index=int(readout(h)[0,-1].argmax())
        if index==eos:break
        result.append(index);ids.append(index)
    return tok.decode(result)
