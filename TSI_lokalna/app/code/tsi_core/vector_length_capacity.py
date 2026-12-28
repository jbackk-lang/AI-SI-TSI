import torch
from torch import nn
from vector_scale_relation import VectorScaleInvariantRelation
from vector_geometric_relation import VectorGeometricRelation
class VectorLengthCapacity(nn.Module):
 def __init__(self,base):
  super().__init__();self.base=base
  for p in base.parameters():p.requires_grad_(False)
  self.residual=nn.Sequential(nn.Linear(4,96),nn.Tanh(),nn.Linear(96,96));nn.init.zeros_(self.residual[-1].weight);nn.init.zeros_(self.residual[-1].bias)
 def relation_vector(self,left,right):
  a,b=VectorScaleInvariantRelation.normalize_pair(left,right);features=(VectorGeometricRelation.geometry(a,b)-self.base.feature_mean)/self.base.feature_std
  return self.base.relation_vector(left,right).detach()+self.residual(features)
