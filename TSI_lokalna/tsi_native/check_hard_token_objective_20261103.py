"""Verify difficult-token gradient is not diluted by easy target continuation."""
import json
from pathlib import Path
import torch
from hard_token_objective_20261103 import hard_token_loss

def main():
    a=torch.tensor([[-5.,-.01,-.01,-.01]],requires_grad=True)
    b=torch.cat((a.detach(),torch.full((1,96),-.01)),1).requires_grad_()
    short=hard_token_loss(a,torch.ones_like(a,dtype=torch.bool))
    long=hard_token_loss(b,torch.ones_like(b,dtype=torch.bool))
    short.backward();long.backward()
    ignored=torch.tensor([[-5.,-999.]],requires_grad=True)
    masked=hard_token_loss(ignored,torch.tensor([[True,False]]));masked.backward()
    checks=dict(easy_suffix_does_not_dilute_loss=bool(torch.allclose(short,long)),
        difficult_token_gradient_preserved=bool(torch.allclose(a.grad[0,0],b.grad[0,0])),
        padding_ignored=bool(ignored.grad[0,1]==0),finite_gradient=bool(torch.isfinite(b.grad).all()))
    assert all(checks.values()),checks
    report=dict(checks=checks,passed=True,short_loss=float(short.detach()),long_loss=float(long.detach()),
        difficult_token_gradient=float(a.grad[0,0]),runtime_changed=False)
    Path(__file__).with_name('HARD_TOKEN_OBJECTIVE_CHECK_20261103.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report),flush=True)
if __name__=='__main__':main()
