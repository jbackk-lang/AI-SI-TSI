import unittest
import tempfile
from pathlib import Path
import torch
from .core import TSIRebuilt
from .repair_reading import migrate
from .qualify_repair import compare_transfer
from .snapshots import SnapshotQueue


class RelativeTests(unittest.TestCase):
    def test_milestone_survives_queue_cleanup(self):
        with tempfile.TemporaryDirectory() as folder:
            queue=SnapshotQueue(Path(folder)/'snapshots')
            queue.save({'value':0},0)
            queue.save({'value':1},1)
            saved=queue.pin('accepted-logic')
            queue.save({'value':2},2,is_best=True)
            queue.save({'value':3},3)
            queue.save({'value':4},4)
            self.assertTrue((queue.root/saved['snapshot']/'checkpoint.pt').exists())
            with self.assertRaises(ValueError):queue.pin('accepted-logic')

    def test_new_score_cannot_mask_lost_response(self):
        row=dict(input='old format',expected='kot',text='kot',exact=True)
        reference=dict(groups=[dict(group='copy',outputs=[row])])
        self.assertFalse(compare_transfer(reference,reference))
        candidate=dict(groups=[dict(group='copy',outputs=[{**row,'text':'kot kot','exact':False}])])
        self.assertEqual(len(compare_transfer(reference,candidate)),1)

    def test_shared_displacement_and_gradients(self):
        model=TSIRebuilt(width=16,heads=2,layers=1,timdr=False,position_copy=True,relative_copy=True)
        with torch.no_grad():model.relative_copy_bias.copy_(torch.arange(191,dtype=torch.float))
        first=model.ordinal_scores(torch.tensor([0,1,2]),torch.arange(1,8))
        shifted=model.ordinal_scores(torch.tensor([30,31,32]),torch.arange(31,38))
        self.assertTrue(torch.equal(first,shifted))
        self.assertEqual(float(model.ordinal_scores(torch.tensor([95]),torch.tensor([0]))[0,0].detach()),0.)
        shifted.sum().backward();self.assertGreater(float(model.relative_copy_bias.grad.abs().sum()),0)

    def test_optimizer_migration_by_name(self):
        torch.set_num_threads(2);torch.manual_seed(17)
        old=TSIRebuilt(width=16,heads=2,layers=1,timdr=False,position_copy=True,field_router=True)
        opt=torch.optim.AdamW(old.parameters())
        for p in old.parameters():p.grad=torch.ones_like(p)
        opt.step()
        parent=dict(config=old.config,weights=old.state_dict(),optimizer=opt.state_dict())
        new,newopt,teacher=migrate(parent)
        for name,param in old.named_parameters():
            mapped=dict(new.named_parameters())[name]
            self.assertTrue(torch.equal(param,mapped),name)
            self.assertTrue(torch.equal(opt.state[param]['exp_avg'],newopt.state[mapped]['exp_avg']),name)
        self.assertNotIn(new.relative_copy_bias,newopt.state)


if __name__=='__main__':unittest.main()
