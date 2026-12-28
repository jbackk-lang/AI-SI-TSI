from pathlib import Path
import json,random,torch,time
from torch.nn import functional as F
from conversation_frame_reader import FrameModel,features,GOALS,TAGS,LIMIT,ConversationFrameReader,tokens
from unified_dialogue_curriculum import reader_data
W=Path(__file__).resolve().parent;R=W/'unified-conversation-20261024-v1';R.mkdir(exist_ok=True)
assert not (R/'reader.pt').exists(),'Preserve completed run'
torch.set_num_threads(1);torch.manual_seed(241031);rng=random.Random(241031)
data=reader_data();(R/'reader-data.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
model=FrameModel();opt=torch.optim.AdamW(model.parameters(),lr=.003)
cached=[]
for r in data['train']:
    y=torch.full((LIMIT,),-100,dtype=torch.long);y[:len(r['roles'])]=torch.tensor([TAGS.index(t) for t in r['roles']])
    cached.append((features(r['text']),GOALS.index(r['goal']),y))
groups={g:[i for i,r in enumerate(data['train']) if r['goal']==g] for g in GOALS}
steps=240;history=[];start=time.monotonic()
for step in range(steps):
    batch=[cached[rng.choice(groups[g])] for g in GOALS]
    x=torch.stack([r[0] for r in batch]);y=torch.tensor([r[1] for r in batch]);tags=torch.stack([r[2] for r in batch])
    a,b=model(x);loss=F.cross_entropy(a,y)+F.cross_entropy(b.flatten(0,1),tags.flatten())
    opt.zero_grad(set_to_none=True);loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.);opt.step()
    if (step+1)%60==0:print(json.dumps(dict(reader_step=step+1,loss=float(loss.detach()))),flush=True)
torch.save(dict(schema='tsi.dialogue.reader/1',weights=model.state_dict()),R/'reader.pt')
reader=ConversationFrameReader(R/'reader.pt');results=[]
for r in data['held_out']:
    a=reader.read(r['text']);expected={}
    for word,tag in zip(tokens(r['text']),r['roles']):
        if tag!='O':expected.setdefault(tag,[]).append(int(word))
    results.append(dict(**r,actual=a,correct=a['accepted'] and a['goal']==r['goal'] and a['bindings']==expected))
out=dict(total=len(results),correct=sum(r['correct'] for r in results),steps=steps,
         seconds=round(time.monotonic()-start,2),rows=results)
(R/'reader-check.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in out.items() if k!='rows'}),flush=True)
