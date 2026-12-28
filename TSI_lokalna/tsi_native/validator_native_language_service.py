"""Local native TSI language weights; separate from exact mathematical evidence."""
from pathlib import Path
import json,threading,hashlib
class NativeLanguage:
 def __init__(self,root):
  self.folder=Path(root)/'tsi_native_language';self.lock=threading.RLock();self.model=None
 def status(self):
  path=self.folder/'active.json';meta=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
  return dict(available=bool(meta),loaded=self.model is not None,model_id=meta.get('model_id'),parameters=meta.get('parameters'),languages=['pl'] if meta else [],scope='native language generation; mathematical results remain solver-verified')
 def reply(self,text,language='pl',context=None):
  if language!='pl':return dict(status='needs_clarification',answer='This language model is currently trained for Polish.',verified=False)
  if not isinstance(text,str) or not text.strip() or len(text)>1500:raise ValueError('Podaj tekst o długości 1–1500 znaków.')
  if context is not None and not isinstance(context,(str,dict)):raise ValueError('Niepoprawny format kontekstu.')
  source=context if isinstance(context,str) else context.get('text','') if context else ''
  if not isinstance(source,str):raise ValueError('Kontekst musi zawierać tekst.')
  prompt=(source.strip()+'\n'+text.strip()) if source.strip() else text.strip()
  with self.lock:
   import torch
   if self.model is None:
    from tokenizers import Tokenizer
    from .generator import Generator
    meta=json.loads((self.folder/'active.json').read_text(encoding='utf-8'));path=self.folder/'model.pt'
    if hashlib.sha256(path.read_bytes()).hexdigest()!=meta['sha256']:raise ValueError('Niezgodna suma kontrolna modelu językowego.')
    cp=torch.load(path,weights_only=True,map_location='cpu')
    if cp.get('format')!='tsi_native_language_foundation_v1':raise ValueError('Nieobsługiwany format wag językowych.')
    self.device=torch.device('cuda' if torch.cuda.is_available() else 'cpu');self.tokenizer=Tokenizer.from_str(cp['tokenizer_json']);self.model=Generator(**cp['config']);self.model.load_state_dict(cp['weights']);self.model.to(self.device).eval();self.meta=meta
   tok=self.tokenizer;bos,user,assistant,eos=[tok.token_to_id(s) for s in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
   ids=[bos,user]+tok.encode(prompt).ids+[assistant]
   capacity=self.model.config['context']
   if len(ids)>capacity-2:raise ValueError('Tekst przekracza pojemność kontekstu modelu językowego; podziel go na krótsze fragmenty.')
   generated=[];terminated=False
   with torch.inference_mode():
    for _ in range(min(100,capacity-len(ids))):
     token=int(self.model(torch.tensor([ids],device=self.device))[0,-1].argmax())
     if token==eos:terminated=True;break
     generated.append(token);ids.append(token)
   return dict(status='generated' if terminated else 'incomplete_generation',answer=tok.decode(generated),verified=False,model_id=self.meta['model_id'],device=str(self.device),generation_complete=terminated)
