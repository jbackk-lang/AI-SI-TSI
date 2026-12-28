"""Learn an output correction for irrelevant sources; no stored answer phrases."""
from torch import nn
from rehearsed_joint import RehearsedJoint,restore_rehearsed

class SourceLearningJoint(RehearsedJoint):
    def decode_context(self,h,prob,present):
        correction=self.absence_adapter(h)
        return h+correction*prob[:,:1,None]*present.any(-1)[:,None,None]
    def checkpoint(self,template,step):
        cp=super().checkpoint(template,step);cp['format']='tsi_source_learning_joint_v1';return cp

def extend_source_learning(model):
    model.__class__=SourceLearningJoint
    model.absence_adapter=nn.Linear(model.cores[1].width,model.cores[1].width)
    nn.init.zeros_(model.absence_adapter.weight);nn.init.zeros_(model.absence_adapter.bias)
    return model.eval()

def restore_source_learning(cp):
    old={**cp,'format':'tsi_rehearsed_joint_v1','weights':{k:v for k,v in cp['weights'].items() if not k.startswith('absence_adapter.')}}
    model=extend_source_learning(restore_rehearsed(old));model.load_state_dict(cp['weights'],strict=True);return model.eval()
