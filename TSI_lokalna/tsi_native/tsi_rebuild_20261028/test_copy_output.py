import unittest
import torch
from .core import TSIRebuilt,EOS,encode
from .copy_output import copy_example,pack_examples,balanced_output_loss
from .repair_reading import migrate


class OutputTests(unittest.TestCase):
    def test_complete_bytes_and_labels_in_each_protocol(self):
        rows=[copy_example('pełen chęci',style) for style in ('plain','completion','echo')]
        source,prefix,target,positions=pack_examples(rows)
        for i,row in enumerate(rows):
            n=len(encode(row['answer']))
            self.assertEqual(source[i,1:n+1].tolist(),encode(row['answer']))
            self.assertEqual(target[i,n],EOS)
            self.assertEqual(int((target[i]==EOS).sum()),1)
            self.assertEqual(positions[i,:n].tolist(),list(range(1,n+1)))
        with self.assertRaises(ValueError):copy_example('a'*90,'echo')

    def test_stop_gradient_is_not_diluted_by_longer_rows(self):
        rows=[copy_example('a'),copy_example('abcdefgh')]
        _,_,target,_=pack_examples(rows)
        logp=torch.full((*target.shape,260),-.1,requires_grad=True)
        gate=torch.full((*target.shape,1),.5,requires_grad=True)
        nll,gate_loss=balanced_output_loss(logp,gate,target)
        (nll+gate_loss).backward()
        self.assertAlmostEqual(float(logp.grad[0,1,EOS]),float(logp.grad[1,8,EOS]))
        self.assertEqual(float(logp.grad[0,2:].abs().sum()),0.)

    def test_zero_boundary_preserves_parent_and_cache(self):
        torch.set_num_threads(2);torch.manual_seed(712)
        old=TSIRebuilt(width=32,heads=2,layers=1,timdr=False,position_copy=True,relative_copy=True,field_router=True)
        optimizer=torch.optim.AdamW(old.parameters())
        parent=dict(config=old.config,weights=old.state_dict(),optimizer=optimizer.state_dict())
        new,_,_=migrate(parent,boundary_gate=True);old.eval();new.eval()
        source,prefix,_,_=pack_examples([copy_example('a b'),copy_example('łódź')])
        with torch.no_grad():
            expected=old(source,prefix)[0];actual=new(source,prefix)[0]
        self.assertTrue(torch.equal(expected,actual))
        for task,texts in (('copy',['a b =','łódź =']),('field',['slowo=kot;typ=ssak;?typ='])):
            self.assertEqual(new.generate_many(texts,12,task,True),new.generate_many(texts,12,task,False))

    def test_boundary_receives_gradients_and_reads_following_byte(self):
        torch.set_num_threads(2);torch.manual_seed(24)
        model=TSIRebuilt(width=32,heads=2,layers=1,timdr=False,position_copy=True,relative_copy=True,boundary_gate=True)
        source,prefix,target,_=pack_examples([copy_example('a b')])
        lp,_,g=model(source,prefix)
        sum(balanced_output_loss(lp,g,target)).backward()
        self.assertGreater(float(model.copy_boundary.weight.grad.abs().sum()),0)
        self.assertGreater(float(model.embedding.weight.grad.abs().sum()),0)

    def test_two_rate_optimizer_continues_exactly(self):
        torch.set_num_threads(2);torch.manual_seed(52)
        old=TSIRebuilt(width=32,heads=2,layers=1,timdr=False,position_copy=True,relative_copy=True,boundary_gate=True)
        named=dict(old.named_parameters());groups=[]
        for is_boundary,lr in ((False,.0001),(True,.001)):
            names=[n for n in named if n.startswith('copy_boundary.')==is_boundary]
            groups.append(dict(params=[named[n] for n in names],parameter_names=names,lr=lr))
        optimizer=torch.optim.AdamW(groups)
        for p in old.parameters():p.grad=torch.ones_like(p)
        optimizer.step()
        parent=dict(config=old.config,weights=old.state_dict(),optimizer=optimizer.state_dict())
        new,newopt,_=migrate(parent,True)
        self.assertEqual([g['lr'] for g in newopt.param_groups],[.0001,.001])
        for network,opt in ((old,optimizer),(new,newopt)):
            for p in network.parameters():p.grad=torch.ones_like(p)
            opt.step()
        for name,p in new.named_parameters():self.assertTrue(torch.equal(p,named[name]),name)


if __name__=='__main__':unittest.main()
