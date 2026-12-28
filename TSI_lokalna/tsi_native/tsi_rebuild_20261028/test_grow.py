import math
import unittest
import torch
from .core import TSIRebuilt
from .fields import pack,example,KEYS
from .grow import widen,optimizer_state


class GrowthTests(unittest.TestCase):
    def test_function_preserved_in_width_depth_and_uneven_ff_expansion(self):
        torch.set_num_threads(2);torch.manual_seed(783)
        old=TSIRebuilt(width=32,heads=2,layers=1,field_router=True,position_copy=True,bounded_copy=True).double()
        old.eval()
        rows=[example(dict(slowo='łódź',typ='rzeczownik'),key,order) for key in KEYS for order in (KEYS,KEYS[::-1])]
        source,prefix,target,_=pack(rows,torch.device('cpu'))
        opt=torch.optim.AdamW(old.parameters(),lr=.0001)
        loss=sum(torch.nn.functional.nll_loss(old(source,prefix,task=task)[0].transpose(1,2),target,ignore_index=-100) for task in ('copy','field'))
        loss.backward();opt.step();opt.zero_grad()
        config={**old.config,'width':64,'heads':4,'layers':2,'ff_width':200,'position_score_scale':1/math.sqrt(2)}
        new=widen(old,config);new.eval()
        for task in ('copy','field'):
            with torch.no_grad():
                before=old(source,prefix,task=task)[0];after=new(source,prefix,task=task)[0]
            self.assertLess(float((before-after).abs().max()),1e-8,task)
        grown_state=optimizer_state(old,new,opt.state_dict())
        target_opt=torch.optim.AdamW(new.parameters());target_opt.load_state_dict(grown_state)
        for param,state in target_opt.state.items():
            self.assertEqual(state['exp_avg'].shape,param.shape)
            self.assertEqual(state['exp_avg_sq'].shape,param.shape)
            self.assertTrue(torch.isfinite(state['exp_avg']).all())
            self.assertTrue((state['exp_avg_sq']>=0).all())
        self.assertTrue(all(p.requires_grad for p in new.parameters()))


if __name__=='__main__':unittest.main()
