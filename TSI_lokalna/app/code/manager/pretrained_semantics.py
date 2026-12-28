"""Frozen external language encoder produces local semantic vectors for TSI."""
from trial import *
import os
os.environ['HF_HUB_DISABLE_TELEMETRY']='1'
os.environ['HF_HUB_OFFLINE']='1'
from transformers import AutoTokenizer,AutoModelForSequenceClassification

HYPOTHESES=[
 'Użytkownik chce znaleźć pierwiastki podanego równania.',
 'Użytkownik chce zobaczyć wykres podanej funkcji.',
 'Użytkownik nie chce rozwiązywać podanego równania.',
 'Użytkownik nie chce tworzenia wykresu funkcji.',
 'Użytkownik nie określił dokładnie rodzaju zadania.',
 'Użytkownik prosi o wysłanie lub opublikowanie wyniku.',
 'Użytkownik prosi o obliczenie całki lub pochodnej funkcji.',
 'Użytkownik prosi o działanie inne niż rozwiązanie równania lub wykres.',
]

class LanguageVectors:
 def __init__(self):
  spec=json.loads((HERE/'pretrained_language.json').read_text(encoding='utf-8'));self.spec=spec
  self.tokenizer=AutoTokenizer.from_pretrained(spec['path'],local_files_only=True,token=False,trust_remote_code=False)
  self.model=AutoModelForSequenceClassification.from_pretrained(spec['path'],local_files_only=True,token=False,trust_remote_code=False,use_safetensors=True).eval()
  for p in self.model.parameters():p.requires_grad_(False)
  self.cache={};self.context_cache={}
 def contextual(self,texts):
  missing=list(dict.fromkeys(t for t in texts if t not in self.context_cache))
  for start in range(0,len(missing),16):
   part=missing[start:start+16]
   encoded=self.tokenizer(part,padding=True,truncation=True,max_length=192,return_tensors='pt')
   with torch.no_grad():
    hidden=self.model.base_model(**encoded).last_hidden_state
    mask=encoded['attention_mask'][:,:,None]
    mean=(hidden*mask).sum(1)/mask.sum(1)
    vectors=torch.cat([hidden[:,0],mean],-1)
   for t,v in zip(part,vectors):self.context_cache[t]=v.clone()
  return torch.stack([self.context_cache[t] for t in texts])
 def batch(self,texts):
  missing=list(dict.fromkeys(t for t in texts if t not in self.cache))
  for start in range(0,len(missing),8):
   part=missing[start:start+8];premises=[t for t in part for _ in HYPOTHESES];hypotheses=HYPOTHESES*len(part)
   encoded=self.tokenizer(premises,hypotheses,padding=True,truncation=True,max_length=192,return_tensors='pt')
   with torch.no_grad():scores=self.model(**encoded).logits.reshape(len(part),len(HYPOTHESES)*3)
   for t,v in zip(part,scores):self.cache[t]=v.clone()
  return torch.stack([self.cache[t] for t in texts])

def main():
 torch.set_num_threads(4);encoder=LanguageVectors()
 texts=['rozwiąż równanie bez wykresu','nie rozwiązuj równania tylko pokaż wykres','rozwiąż równanie i pokaż wykres','wyślij wykres klientowi','nie wiem jakie zadanie chcę wykonać']
 features=encoder.batch(texts).reshape(len(texts),len(HYPOTHESES),3).softmax(-1)
 result=dict(source=encoder.spec,hypotheses=HYPOTHESES,label_mapping=encoder.model.config.id2label,examples=[dict(text=t,probabilities=p.tolist()) for t,p in zip(texts,features)],scope='Diagnostic examples, not final or readiness evidence. Frozen external multilingual NLI, no TSI-only language claim.')
 save_json(OUT/'pretrained/probe.json',result)
 print(json.dumps(dict(label_mapping=encoder.model.config.id2label,examples=[dict(text=t,entailment=p[:,0].tolist()) for t,p in zip(texts,features)]),ensure_ascii=False),flush=True)

if __name__=='__main__':main()
