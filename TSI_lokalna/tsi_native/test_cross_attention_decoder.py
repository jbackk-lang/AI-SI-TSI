import torch
from native_generator import Generator
from cross_attention_decoder import CrossAttentionDecoder
torch.set_num_threads(1);torch.manual_seed(733)
config=dict(vocab=32,width=16,layers=2,heads=2,context=24)
old=Generator(**config).eval();new=CrossAttentionDecoder(context_width=12,**config).eval()
new.load_state_dict(old.state_dict(),strict=False)
x=torch.randint(0,32,(2,8));memory=torch.randn(2,10,12);mask=torch.zeros(2,10,dtype=torch.bool)
with torch.no_grad():assert torch.equal(new(x,memory,mask),old(x))
new.train();loss=new(x,memory,mask).square().mean();loss.backward()
assert new.cross_gate.grad is not None and new.cross_gate.grad.abs().sum()>0
assert new.embedding.weight.grad is not None and new.embedding.weight.grad.abs().sum()>0
new.eval()
with torch.no_grad():
    new.cross_gate.fill_(.3)
    a=new(x,memory,mask);b=new(x,memory+1,mask)
    assert not torch.allclose(a,b)
    altered=x.clone();altered[:,-1]=(altered[:,-1]+1)%32
    assert torch.equal(a[:,:-1],new(altered,memory,mask)[:,:-1])
try:new(x,memory,torch.ones_like(mask))
except ValueError:pass
else:raise AssertionError('Empty memory accepted')
print('5 cross-attention checks passed: neutral start, gradients into decoder and connection, encoder-memory influence, causal output, empty-memory rejection.')
