"""Protect previously learned definition readout while rehearsing fact readout."""
import copy
from torch import nn
from joint_core import JointCoreTSI,restore_joint

class RehearsedJoint(JointCoreTSI):
    def definition_gate_logits(self,h):return self.definition_readout['gate'](h)
    def definition_pointer_components(self):return self.definition_readout['query'],self.definition_readout['key'],self.definition_readout['position']
    def checkpoint(self,template,step):
        cp=super().checkpoint(template,step);cp.update(format='tsi_rehearsed_joint_v1',readout_protection='Separate learned definition and fact pointer/gate matrices; shared backbones and decoder')
        return cp

def protect_definitions(model,reference):
    model.__class__=RehearsedJoint
    model.definition_readout=nn.ModuleDict({'query':copy.deepcopy(reference.cores[1].query),'key':copy.deepcopy(reference.cores[1].key),'gate':copy.deepcopy(reference.cores[1].gate),'position':copy.deepcopy(reference.source_position)})
    return model.eval()

def restore_rehearsed(cp):
    plain={**cp,'format':'tsi_joint_definition_core_v1','weights':{k:v for k,v in cp['weights'].items() if not k.startswith('definition_readout.')}}
    model=restore_joint(plain);protect_definitions(model,model);model.load_state_dict(cp['weights'],strict=True)
    return model.eval()
