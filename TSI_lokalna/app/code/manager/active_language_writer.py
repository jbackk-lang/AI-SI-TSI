"""Verified active language-writer selection, preserving legacy inference shape."""
from pathlib import Path
import hashlib,json
import torch
from torch import nn
ROOT=Path(__file__).parent
class PlanAdapter(nn.Module):
 def __init__(self,model):super().__init__();self.model=model
 def forward(self,tokens,features):
  prefix=features.new_zeros((features.shape[0],10));prefix[:,1]=1
  return self.model(tokens,torch.cat([prefix,features],dim=1))
def load_active(config_path=None):
 config=json.loads(Path(config_path or ROOT/'active_language_writer.json').read_text(encoding='utf-8'))
 path=(ROOT/config['checkpoint']).resolve()
 if not path.is_relative_to(ROOT.resolve()) or hashlib.sha256(path.read_bytes()).hexdigest()!=config['sha256']:raise ValueError('Aktywny model językowy nie przeszedł kontroli integralności.')
 if config['backend']=='slot_copy':
  from slot_copy_language import load
  model,vocab=load(path)
 elif config['backend']=='rehearsal':
  from language_rehearsal import RehearsalWriter
  checkpoint=torch.load(path,map_location='cpu',weights_only=True);model=RehearsalWriter(len(checkpoint['vocab']),checkpoint['hidden']);model.load_state_dict(checkpoint['state_dict']);model=PlanAdapter(model);vocab=checkpoint['vocab']
 else:raise ValueError('Nieznany model językowy.')
 model.eval();return model,vocab
