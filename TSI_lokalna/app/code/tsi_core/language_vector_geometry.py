"""Language-only geometric features. No word dictionary, operator/truth/answer decoder."""
import torch

def finite(v):
 if not torch.isfinite(v).all():raise ValueError('Nonfinite language vector')
 return v

def length(v):return finite(v).norm(dim=-1,keepdim=True)

def direction(v,eps=1e-6):return finite(v)/length(v).clamp_min(eps)

def scale_degree(v,degree):
 degree=torch.as_tensor(degree,dtype=v.dtype,device=v.device)
 if not torch.isfinite(degree).all() or (degree<0).any():raise ValueError('Degree must be finite nonnegative')
 while degree.ndim<v.ndim:degree=degree.unsqueeze(-1)
 return finite(v)*degree

def relation_features(left,right,eps=1e-6):
 if left.shape!=right.shape:raise ValueError('Language vectors must have same shape')
 l=length(left);r=length(right);u=direction(left,eps);w=direction(right,eps)
 # Feed features to learned language relation head; signs are not truth labels.
 return dict(left_length=l,right_length=r,relative_length=(l-r)/(l+r).clamp_min(eps),cosine=(u*w).sum(-1,keepdim=True),difference=finite(left)-finite(right),midpoint=(finite(left)+finite(right))/2)

def project_role(v,role_direction,eps=1e-6):
 axis=direction(role_direction,eps)
 return finite(v).mul(axis).sum(-1,keepdim=True)*axis

def learned_transform(v,matrix,bias=None):
 out=finite(v)@finite(matrix).transpose(-1,-2)
 return finite(out if bias is None else out+finite(bias))
