from pathlib import Path
import copy,hashlib,json,random,time,torch
from torch.nn import functional as F
from conversation_frame_reader import FrameModel,ConversationFrameReader,features,tokens,GOALS,TAGS,LIMIT
from unified_dialogue_curriculum import row
W=Path(__file__).resolve().parent;R=W/'lexical-intent-reader-20261025-v1';R.mkdir(exist_ok=True);assert not (R/'result.json').exists()
torch.set_num_threads(1);torch.manual_seed(252510);rng=random.Random(252510)
parent=W/'language-foundation-20261024-v1/history-memory-2/reader.pt';cp=torch.load(parent,weights_only=True,map_location='cpu');old=ConversationFrameReader(parent)
base=json.loads((W/'language-foundation-20261024-v1/history-dependent-1/reader-training-v3/data.json').read_text(encoding='utf-8'))
old_rows=list({r['text']:r for r in base['train']+base['old_held_out']}.values())
def bindings(r):
 out={};words=tokens(r['text'])
 for i,(w,t) in enumerate(zip(words,r['roles'])):
  if t!='O':out.setdefault(t,[]).append((-1 if i and words[i-1]=='-' else 1)*int(w))
 return out
def correct(r,d):return d['accepted'] and d['goal']==r['goal'] and d['bindings']==bindings(r)
protected=[r for r in old_rows if correct(r,old.read(r['text']))]
forms=['Co oznacza {w}?','Wyjaśnij słowo {w}.','Jak rozumiesz słowo {w}?','Podaj znaczenie słowa {w}.','Jakie znaczenie ma tutaj {w}?','Co w tym opisie oznacza {w}?','Co znaczy określenie {w}?','Objaśnij znaczenie słowa {w}.']
words=['zamek','godzina','minuta','termin','wczoraj','wcześniej','teraz','sygnał','kąt','równanie','stan','liczba 7','glip','vopa','rund']
words+=['gl'+a+b+'k' for a in 'aeiou' for b in 'bdfkmnprst']
def lexical(text):return row(text,'other',['O' for word in tokens(text) if word.isdigit()])
new=[lexical(f.format(w=w)) for w in words for f in forms]
dev=[lexical(f.format(w=w)) for w in ('zup','larm','morp') for f in forms]
held=[lexical(f.format(w=w)) for w in ('piv','fim','rovek','taz','suf','ner','bim') for f in forms]
assert not ({r['text'] for r in new}&{r['text'] for r in dev+held})
model=FrameModel();model.load_state_dict(cp['weights']);model.eval();opt=torch.optim.AdamW(model.parameters(),lr=1e-4,weight_decay=0)
rows=protected+new;encoded=[]
for r in rows:
 tags=torch.full((LIMIT,),-100,dtype=torch.long);tags[:len(r['roles'])]=torch.tensor([TAGS.index(t) for t in r['roles']]);encoded.append((features(r['text']),GOALS.index(r['goal']),tags))
groups={g:[i for i,r in enumerate(protected) if r['goal']==g] for g in GOALS}
with torch.inference_mode():
 teacher_g=[];teacher_r=[]
 for start in range(0,len(protected),64):
  x=torch.stack([r[0] for r in encoded[start:start+64]]);a,b=old.model(x);teacher_g.extend(a.softmax(-1).unbind());teacher_r.extend(b.softmax(-1).unbind())
teacher_g=torch.stack(teacher_g).clone();teacher_r=torch.stack(teacher_r).clone()
def evaluate(checks):
 temporary=R/'checking.pt';torch.save(dict(schema='tsi.dialogue.reader/1',weights=model.state_dict()),temporary);reader=ConversationFrameReader(temporary)
 decisions=[reader.read(r['text']) for r in checks];return sum(correct(r,d) for r,d in zip(checks,decisions)),decisions
initial_held=[old.read(r['text']) for r in held];initial=sum(correct(r,d) for r,d in zip(held,initial_held))
print(json.dumps(dict(phase='baseline',old_controls=len(protected),new_training=len(new),held=initial,held_total=len(held))),flush=True)
best=copy.deepcopy(model.state_dict());best_dev=-1;selected=0;history=[];started=time.monotonic()
for step in range(1,241):
 old_ids=[rng.choice(groups[g]) for g in GOALS for _ in range(2) if groups[g]]
 ids=old_ids+[len(protected)+rng.randrange(len(new)) for _ in range(12)]
 x=torch.stack([encoded[i][0] for i in ids]);y=torch.tensor([encoded[i][1] for i in ids]);tags=torch.stack([encoded[i][2] for i in ids]);a,b=model(x)
 loss=F.cross_entropy(a,y)+F.cross_entropy(b.flatten(0,1),tags.flatten(),weight=torch.tensor([.2,2.,2.,2.,2.]))
 n=len(old_ids);loss=loss+.75*F.kl_div(a[:n].log_softmax(-1),teacher_g[old_ids],reduction='batchmean')
 loss=loss+.1*F.kl_div(b[:n].log_softmax(-1),teacher_r[old_ids],reduction='batchmean')/LIMIT
 opt.zero_grad(set_to_none=True);loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.);opt.step()
 if step%40:continue
 retained,_=evaluate(protected);development,_=evaluate(dev);item=dict(step=step,old=retained,old_total=len(protected),dev=development,dev_total=len(dev),seconds=round(time.monotonic()-started,1));history.append(item);print(json.dumps(item),flush=True)
 if retained==len(protected) and development>best_dev:best=copy.deepcopy(model.state_dict());best_dev=development;selected=step
 if time.monotonic()-started>180:break
model.load_state_dict(best);target=R/'reader.pt';torch.save(dict(schema='tsi.dialogue.reader/1',weights=model.state_dict()),target)
final=ConversationFrameReader(target);after=[final.read(r['text']) for r in held];retained=sum(correct(r,final.read(r['text'])) for r in protected)
result=dict(parent_sha256=hashlib.sha256(parent.read_bytes()).hexdigest(),sha256=hashlib.sha256(target.read_bytes()).hexdigest(),selected_step=selected,training_n=len(new),old_before=len(protected),old_after=retained,held_before=initial,held_after=sum(correct(r,d) for r,d in zip(held,after)),held_total=len(held),checks=[dict(text=r['text'],before=b,after=a,correct=correct(r,a)) for r,b,a in zip(held,initial_held,after)],qualified=selected>0 and retained==len(protected) and all(correct(r,d) for r,d in zip(held,after)),production_changed=False)
(R/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8');(R/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in result.items() if k!='checks'}),flush=True)
