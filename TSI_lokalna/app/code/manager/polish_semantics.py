"""Native Polish pretrained encoder, safely converted to local safetensors."""
from pretrained_semantics import *
sys.path.insert(0,str(HERE/'vendor'))
from transformers import AutoModel
import shutil

class PolishVectors(LanguageVectors):
 def __init__(self):
  spec=json.loads((HERE/'pretrained_polish_safe.json').read_text(encoding='utf-8'));self.spec=spec
  self.tokenizer=AutoTokenizer.from_pretrained(spec['path'],local_files_only=True,token=False,trust_remote_code=False,use_fast=True)
  self.model=AutoModel.from_pretrained(spec['path'],local_files_only=True,token=False,trust_remote_code=False,use_safetensors=True).eval()
  for p in self.model.parameters():p.requires_grad_(False)
  self.cache={};self.context_cache={}

def prepare():
 torch.set_num_threads(4)
 spec=json.loads((HERE/'pretrained_polish.json').read_text(encoding='utf-8'));target=HERE/'polish_encoder_safe'
 if target.exists():raise RuntimeError('Polish encoder already prepared')
 tokenizer=AutoTokenizer.from_pretrained(spec['path'],local_files_only=True,token=False,trust_remote_code=False,use_fast=True)
 # torch>=2.6 restricted weights-only loader; no remote model code executed.
 model=AutoModel.from_pretrained(spec['path'],local_files_only=True,token=False,trust_remote_code=False,use_safetensors=False,weights_only=True)
 model.save_pretrained(target,safe_serialization=True);tokenizer.save_pretrained(target)
 source=Path(spec['path'])/'README.md'
 if source.is_file():shutil.copy2(source,target/'ORIGINAL_MODEL_CARD.md')
 notice=f"HerBERT by {spec['authors']}\nSource: {spec['source']}\nRevision: {spec['revision']}\nLicense: CC BY 4.0\nOriginal weights converted locally to safetensors without changing encoder parameters. Later task adapters must be identified separately.\n"
 (target/'ATTRIBUTION.txt').write_text(notice,encoding='utf-8')
 spec.update(original_path=spec['path'],path=str(target),weight_format='model.safetensors',weights_sha256=sha(target/'model.safetensors'),conversion='restricted weights_only loader followed by safe serialization')
 save_json(HERE/'pretrained_polish_safe.json',spec)
 print(json.dumps(dict(status='prepared',model=spec['model'],hidden_size=model.config.hidden_size,layers=model.config.num_hidden_layers,tokenizer_fast=tokenizer.is_fast)),flush=True)

if __name__=='__main__':prepare()
