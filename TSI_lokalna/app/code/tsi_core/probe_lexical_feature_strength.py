from pathlib import Path
import torch,json
from torch.nn import functional as F
from system import TSISystem
ROOT=Path(__file__).parent;torch.set_num_threads(1)
rows=[]
for step in range(1902,1951,8):rows.extend(torch.load(ROOT/f'artifacts/word_lexical_comparison/lexical/step_{step}.pt',weights_only=True,map_location='cpu')['last_batch'])
system=TSISystem(ROOT/'artifacts/best/word_lexical_1950.pt');model=system.language
weight=model.lexical_projection.weight.detach().clone();bias=model.lexical_projection.bias.detach().clone();report={'scope':'TRAINING-only read-only sensitivity; temporary in-memory feature scaling; no saved weights changed, no test-selected inference scale','arms':{}};baseline=None
for scale in [0.,.5,1.,2.,4.]:
 with torch.no_grad():model.lexical_projection.weight.copy_(weight*scale);model.lexical_projection.bias.copy_(bias*scale)
 flags=[];losses=[];opflags=[];argflags=[]
 with torch.no_grad():
  for start in range(0,len(rows),64):
   batch=rows[start:start+64];o,p,t=model([r['text'] for r in batch]);gold=torch.tensor([r['operator'] for r in batch]);args=[]
   for r,tokens in zip(batch,t):args.append([next(i for i,(_,a,b) in enumerate(tokens) if a==r['spans'][2*h] and b==r['spans'][2*h+1]+1) for h in range(2)])
   args=torch.tensor(args);mask=torch.ones_like(args,dtype=torch.bool);mask[(gold==0)|(gold==6),1]=False
   loss=F.cross_entropy(o,gold)+F.cross_entropy(p.reshape(-1,p.shape[-1])[mask.reshape(-1)],args.reshape(-1)[mask.reshape(-1)]);losses.append(float(loss)*len(batch))
   oc=o.argmax(-1)==gold;ac=((p.argmax(-1)==args)|~mask).all(-1);flags.extend((oc&ac).tolist());opflags.extend(oc.tolist());argflags.extend(ac.tolist())
 report['arms'][str(scale)]={'n':len(rows),'exact':sum(flags),'operator':sum(opflags),'arguments':sum(argflags),'mean_native_loss':sum(losses)/len(rows),'flags':flags};print(scale,report['arms'][str(scale)]['exact'],report['arms'][str(scale)]['mean_native_loss'],flush=True)
with torch.no_grad():model.lexical_projection.weight.copy_(weight);model.lexical_projection.bias.copy_(bias)
base=report['arms']['1.0']['flags']
for v in report['arms'].values():v['lost_training_correct']=sum(a and not b for a,b in zip(base,v.pop('flags')))
(ROOT.parents[1]/'outputs/TSI_CECHY_SILA_DIAGNOZA_TRENING.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
