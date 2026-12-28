"""Trained grammatical writer with exact numeric/unit copying and closed-grammar audit.
A hybrid experiment, not unconstrained Polish NLP. Standalone; no active TSI core changes.
"""
from pathlib import Path
import argparse,copy,json,re,time,unicodedata
from decimal import Decimal,InvalidOperation
import torch
from torch import nn
from quantity_communication import ENTITIES,MODES,UNITS,teacher
ROOT=Path(__file__).parent
SIZES=[len(ENTITIES),len(MODES),2]

def normalize(text):
 text=unicodedata.normalize('NFC',text).casefold()
 # Preserve decimal separators; separate only punctuation that ends a sentence.
 text=re.sub(r'(?<!\d)[.]|[.](?!\d)|[?!]',lambda m:' '+m[0]+' ',text)
 return ' '.join(text.split())

def canonical_value(value):
 text=str(value)
 if not re.fullmatch(r'\d{1,20}(?:[.,]\d{1,12})?',text):raise ValueError('Wartość musi być nieujemną liczbą dziesiętną (do 20 cyfr całkowitych i 12 ułamkowych).')
 whole,separator,fraction=text.replace(',','.').partition('.')
 whole=whole.lstrip('0') or '0';fraction=fraction.rstrip('0')
 return whole+('.'+fraction if fraction else '')

def canonical_unit(unit):
 aliases={'cm2':'cm²','cm^2':'cm²','m2':'m²','m^2':'m²','mm2':'mm²','mm^2':'mm²','m3':'m³','m^3':'m³'}
 return aliases.get(unit,unit)

def validate_frame(frame):
 if not isinstance(frame,dict):raise ValueError('Znaczenie musi być obiektem z nazwanymi polami.')
 if any(not isinstance(frame.get(k),str) for k in ('entity','mode','unit')):raise ValueError('Wielkość, rodzaj wypowiedzi i jednostka muszą być tekstem.')
 if set(frame)-{'entity','value','unit','mode'}:raise ValueError('Nieobsługiwane dodatkowe pola; nie są pomijane.')
 if frame.get('entity') not in [e[0] for e in ENTITIES]:raise ValueError('Nieznana wielkość.')
 e=[e[0] for e in ENTITIES].index(frame['entity']);m=MODES.index(frame['mode']) if frame.get('mode') in MODES else -1
 if m<0:raise ValueError('Nieznany rodzaj wypowiedzi.')
 unit=canonical_unit(frame.get('unit',''))
 if unit not in ENTITIES[e][3]:raise ValueError('Jednostka nie pasuje do wielkości.')
 value=canonical_value(frame.get('value')) if m in (0,3) else None
 if m not in (0,3) and frame.get('value') is not None:raise ValueError('Pytanie o nieznaną wartość nie może jednocześnie podawać tej wartości.')
 return dict(entity=frame['entity'],value=value,unit=unit,mode=MODES[m])

def template(e,m,s):
 words=teacher([e,1 if m in (0,3) else 0,UNITS.index(ENTITIES[e][3][0]),m,s]).split()
 return ' '.join('<value>' if w=='2' else '<unit>' if w==ENTITIES[e][3][0] else '<noun>' if w==ENTITIES[e][1] else '<genitive>' if w==ENTITIES[e][2] else w for w in words)

def parse(text):
 text=normalize(text);found=[]
 for e in range(len(ENTITIES)):
  for m in range(len(MODES)):
   for s in range(2):
    pattern=re.escape(template(e,m,s)).replace(re.escape('<noun>'),re.escape(ENTITIES[e][1])).replace(re.escape('<genitive>'),re.escape(ENTITIES[e][2])).replace(re.escape('<value>'),r'(?P<value>\d{1,20}(?:[.,]\d{1,12})?)').replace(re.escape('<unit>'),r'(?P<unit>[^\s]+)')
    match=re.fullmatch(pattern,text)
    if match:
     try:frame=validate_frame(dict(entity=ENTITIES[e][0],value=match.groupdict().get('value'),unit=match.group('unit'),mode=MODES[m]))
     except ValueError:continue
     found.append(dict(frame=frame,plan=[e,m,s],template=template(e,m,s)))
 return dict(status='analyzed',**found[0]) if len(found)==1 else dict(status='needs_clarification',frame=None)

def dataset():
 rows=[]
 for e in range(len(ENTITIES)):
  for m in range(len(MODES)):
   for s in range(2):
    bucket=(e*7+m*3+s*5)%10
    rows.append(dict(plan=[e,m,s],text=template(e,m,s),split='test' if bucket in (0,1) else 'validation' if bucket in (2,3) else 'train'))
 return rows

def features(plan):return [int(plan[j]==i) for j,size in enumerate(SIZES) for i in range(size)]
class PlanWriter(nn.Module):
 def __init__(self,n):
  super().__init__();self.embedding=nn.Embedding(n,24,padding_idx=0);self.condition=nn.Linear(sum(SIZES),64);self.gru=nn.GRU(88,64,batch_first=True);self.output=nn.Linear(64,n)
 def forward(self,tokens,f):
  c=torch.tanh(self.condition(f));x=torch.cat([self.embedding(tokens),c[:,None,:].expand(-1,tokens.shape[1],-1)],-1);y,_=self.gru(x,c[None]);return self.output(y)

def decode(model,plans,vocab):
 ids=torch.ones((len(plans),1),dtype=torch.long);f=torch.tensor([features(p) for p in plans],dtype=torch.float32);done=torch.zeros(len(plans),dtype=torch.bool)
 with torch.no_grad():
  for _ in range(18):
   nxt=model(ids,f)[:,-1].argmax(-1);nxt[done]=0;ids=torch.cat([ids,nxt[:,None]],1);done|=nxt==2
   if bool(done.all()):break
 outputs=[]
 for seq in ids.tolist():
  words=[]
  for i in seq[1:]:
   if i==2:break
   words.append(vocab[i])
  outputs.append(' '.join(words))
 return outputs

def render(skeleton,frame):
 value=frame['value']
 entity=next(e for e in ENTITIES if e[0]==frame['entity'])
 return skeleton.replace('<value>',value if value is not None else '<unexpected_value>').replace('<unit>',frame['unit']).replace('<noun>',entity[1]).replace('<genitive>',entity[2])

def evaluate(model,rows,vocab):
 outputs=decode(model,[r['plan'] for r in rows],vocab);cases=[]
 for r,output in zip(rows,outputs):
  e,m,s=r['plan'];frame=dict(entity=ENTITIES[e][0],value='123.45' if m in (0,3) else None,unit=ENTITIES[e][3][-1],mode=MODES[m]);text=render(output,frame);read=parse(text);ok=read['status']=='analyzed' and read['frame']==frame
  cases.append(dict(plan=r['plan'],expected=r['text'],generated=output,rendered=text,exact=output==r['text'],meaning_preserved=ok,status='verified' if ok else 'generation_rejected'))
 return dict(total=len(rows),exact=sum(c['exact'] for c in cases),meaning_preserved=sum(c['meaning_preserved'] for c in cases),cases=cases)

def load(path):
 checkpoint=torch.load(path,map_location='cpu',weights_only=True);model=PlanWriter(len(checkpoint['vocab']));model.load_state_dict(checkpoint['state_dict']);model.eval();return model,checkpoint['vocab']

def speak_text(model,vocab,frame,style=0):
 try:frame=validate_frame(frame)
 except ValueError as error:return dict(status='needs_clarification',message=str(error))
 if style not in (0,1):return dict(status='needs_clarification',message='Nieznany styl wypowiedzi.')
 e=[e[0] for e in ENTITIES].index(frame['entity']);m=MODES.index(frame['mode']);skeleton=decode(model,[[e,m,style]],vocab)[0];text=render(skeleton,frame);read=parse(text)
 if read.get('frame')!=frame:return dict(status='generation_rejected',message='Wygenerowane zdanie nie zachowało znaczenia.',generated_candidate=text)
 return dict(status='verified',text=re.sub(r'(^|[.!?]\s+)([a-ząćęłńóśźż])',lambda match:match[1]+match[2].upper(),re.sub(r'\s+([.?!])',r'\1',text)),meaning=frame,method='learned_grammar_with_exact_slot_copy',audio=False)

def train(seed,outdir):
 torch.set_num_threads(1);torch.manual_seed(seed);rows=dataset();vocab=['<pad>','<bos>','<eos>']+sorted({w for r in rows for w in r['text'].split()});ix={w:i for i,w in enumerate(vocab)};groups={s:[r for r in rows if r['split']==s] for s in ['train','validation','test']}
 assert {w for r in rows for w in r['text'].split()}<={w for r in groups['train'] for w in r['text'].split()}
 model=PlanWriter(len(vocab));initial=evaluate(model,groups['test'],vocab);seq=[[1]+[ix[w] for w in r['text'].split()]+[2] for r in groups['train']];length=max(map(len,seq));tokens=torch.tensor([s+[0]*(length-len(s)) for s in seq]);f=torch.tensor([features(r['plan']) for r in groups['train']],dtype=torch.float32);opt=torch.optim.Adam(model.parameters(),lr=.01);best=-1;state=None;history=[];stale=0
 for epoch in range(1,1001):
  model.train();opt.zero_grad();loss=nn.functional.cross_entropy(model(tokens[:,:-1],f).reshape(-1,len(vocab)),tokens[:,1:].reshape(-1),ignore_index=0);loss.backward();nn.utils.clip_grad_norm_(model.parameters(),2);opt.step()
  if epoch%25==0:
   model.eval();val=evaluate(model,groups['validation'],vocab);score=val['meaning_preserved'];history.append(dict(epoch=epoch,loss=float(loss.detach()),validation_writer=score,total=val['total']))
   if score>best:best=score;state=copy.deepcopy(model.state_dict());stale=0
   else:stale+=1
   print(json.dumps(dict(seed=seed,**history[-1])),flush=True)
   if score==val['total'] or stale>=8:break
 model.load_state_dict(state);model.eval();report=dict(schema='tsi.slot_copy_writer/2',seed=seed,epochs=epoch,parameters=sum(p.numel() for p in model.parameters()),initial_test=initial,history=history,**{s:evaluate(model,rs,vocab) for s,rs in groups.items()},limits='Hybrid: learned eight grammar templates; noun inflection, numbers and units are copied from explicit lexical/semantic slots. Identical delexicalized templates occur across splits: test measures slot binding on held-out entity/mode/style combinations, NOT unseen grammar generalization. Rule-based closed parser audits text. No arithmetic, unit conversion, general NLP, audio or active-core deployment.')
 outdir.mkdir(parents=True,exist_ok=True);torch.save(dict(state_dict=model.state_dict(),vocab=vocab),outdir/'plan_writer.pt');(outdir/'dataset.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8');(outdir/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(dict(seed=seed,**{s:{k:report[s][k] for k in ['total','exact','meaning_preserved']} for s in groups})),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--seed',type=int,default=17);p.add_argument('--out',type=Path,default=ROOT/'slot_copy_experiment_v2/seed17');p.add_argument('--frame');p.add_argument('--checkpoint',type=Path);p.add_argument('--style',type=int,default=0);p.add_argument('--read');a=p.parse_args()
 if a.read:print(json.dumps(parse(a.read),ensure_ascii=False,indent=2))
 elif a.frame:
  model,vocab=load(a.checkpoint or a.out/'plan_writer.pt');print(json.dumps(speak_text(model,vocab,json.loads(a.frame),a.style),ensure_ascii=False,indent=2))
 else:train(a.seed,a.out)
