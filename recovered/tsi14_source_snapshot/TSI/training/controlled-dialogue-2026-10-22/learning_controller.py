"""Transactional learning: restore parameters and Adam state on harmful updates."""
import copy,math
import torch
class LearningController:
    def __init__(self,module,optimizer,initial_score,min_lr=1e-6,max_lr=3e-4):
        self.module=module;self.optimizer=optimizer;self.score=initial_score
        self.min_lr=min_lr;self.max_lr=max_lr;self.accepted=0;self.rejected=0
        self.saved=None;self.streak=0
    def begin(self):
        if self.saved is not None:raise RuntimeError('Unfinished learning transaction')
        self.saved={'weights':copy.deepcopy(self.module.state_dict()),'optimizer':copy.deepcopy(self.optimizer.state_dict()),'torch_rng':torch.get_rng_state().clone()}
    def finish(self,score,constraints_ok=True):
        if self.saved is None:raise RuntimeError('No learning transaction')
        accepted=constraints_ok and math.isfinite(score) and score<=self.score
        if accepted:
            self.score=score;self.accepted+=1;self.streak+=1
            if self.streak>=3:
                for g in self.optimizer.param_groups:g['lr']=min(self.max_lr,g['lr']*1.05)
                self.streak=0
        else:
            self.module.load_state_dict(self.saved['weights'])
            self.optimizer.load_state_dict(self.saved['optimizer'])
            torch.set_rng_state(self.saved['torch_rng'])
            for g in self.optimizer.param_groups:g['lr']=max(self.min_lr,g['lr']*.5)
            self.rejected+=1;self.streak=0
        self.saved=None
        return {'accepted':accepted,'constraints_ok':constraints_ok,'observed_score':score,'retained_score':self.score,'lr':self.optimizer.param_groups[0]['lr'],'accepted_windows':self.accepted,'rolled_back_windows':self.rejected}
