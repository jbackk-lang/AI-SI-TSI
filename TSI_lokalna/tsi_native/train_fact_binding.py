"""Counterfactual factual binding curriculum; separate research checkpoint only."""
from pathlib import Path
import json,time,random,re,os
import torch
from torch.nn import functional as F
from tokenizers import Tokenizer
from native_generator import Generator
W=Path(__file__).resolve().parent;R=W/'fact-binding-20261023-v3';R.mkdir(exist_ok=True)
if (R/'protocol.json').exists():raise RuntimeError('Existing experiment is preserved')
rng=random.Random(231023);torch.manual_seed(231023);torch.set_num_threads(1)
names=[('Ola','Oli'),('Ania','Ani'),('Jan','Jana'),('Igor','Igora')]
colors=['niebieski','czerwony','zielony','żółty']
rows=[];dev=[]
for name,gen in names:
 for color in colors:
  for hour in range(7,22):
   other=colors[(colors.index(color)+1)%len(colors)]
   text=f'{name} ma {color} plecak. Spotkanie jest o {hour}.'
   reverse=f'Spotkanie jest o {hour}. {name} ma {color} plecak.'
   for kind,question,answer,wrong,value in [
    ('color',f'Jakiego koloru jest plecak {gen}?',f'Plecak {gen} jest {color}.',f'Plecak {gen} jest {other}.',color),
    ('time','O której jest spotkanie?',f'Spotkanie jest o {hour}.',f'Spotkanie jest o {7+(hour-6)%15}.',str(hour))]:
    for source in (text,reverse):rows.append(dict(prompt=source+' '+question,answer=answer,wrong=wrong,value=value,kind=kind))
   if name=='Ola' and hour in (10,14,19):
    dev.extend([dict(prompt=f'{name} ma {color} plecak, a spotkanie zaczyna się o {hour}. Podaj kolor plecaka {gen}.',value=color,kind='color'),dict(prompt=f'{name} ma {color} plecak, a spotkanie zaczyna się o {hour}. Podaj godzinę spotkania.',value=str(hour),kind='time')])
(R/'curriculum.json').write_text(json.dumps(dict(train=rows,development=dev,scope='Engineering correction, not a blind general-language test'),ensure_ascii=False,indent=2),encoding='utf-8')
(R/'protocol.json').write_text(json.dumps(dict(method='Weighted factual tokens plus contrastive wrong-value penalty; paired contexts with color and time',parent='native-language-semantic-20261023',automatic_deployment=False,max_steps=400,max_seconds=600,train_rows=len(rows),development_rows=len(dev)),indent=2),encoding='utf-8')
parent=W/'native-language-semantic-20261023'
while not (parent/'report.json').exists():
 (R/'status.json').write_text(json.dumps(dict(running=True,phase='waiting_for_semantic_training_to_finish')),encoding='utf-8');time.sleep(10)
cp=torch.load(parent/'candidate.pt',weights_only=True,map_location='cpu');tok=Tokenizer.from_str(cp['tokenizer_json']);model=Generator(**cp['config']);model.load_state_dict(cp['weights'])
bos,user,assistant,eos,pad=[tok.token_to_id(s) for s in ('[BOS]','[USER]','[ASSISTANT]','[EOS]','[PAD]')]
anchors=[dict(prompt=r['prompt'],answer=r['answer']) for r in json.loads((parent/'report.json').read_text(encoding='utf-8'))['outputs'] if r.get('kind')=='legacy' and r['exact']]
def entry(row,wrong=False):
 prefix=[bos,user]+tok.encode(row['prompt']).ids+[assistant];answer=row['wrong'] if wrong else row['answer'];enc=tok.encode(answer);seq=prefix+enc.ids+[eos]
 pattern=r'\b\d+\b' if row.get('kind')=='time' else '|'.join(map(re.escape,colors)) if row.get('kind')=='color' else '\0'
 spans=[m.span() for m in re.finditer(pattern,answer)]
 weights=[0.]*(len(prefix)-1)+[8. if any(b>s and a<e for s,e in spans) else 1. for a,b in enc.offsets]+[1.]
 return seq[:-1],[-100]*(len(prefix)-1)+enc.ids+[eos],weights
def loss(items):
 n=max(len(a) for a,_,_ in items);x=torch.full((len(items),n),pad,dtype=torch.long);y=torch.full_like(x,-100);w=torch.zeros_like(x,dtype=torch.float)
 for i,(a,b,c) in enumerate(items):x[i,:len(a)]=torch.tensor(a);y[i,:len(b)]=torch.tensor(b);w[i,:len(c)]=torch.tensor(c)
 ce=F.cross_entropy(model(x).flatten(0,1),y.flatten(),ignore_index=-100,reduction='none').view_as(w)
 return (ce*w).sum(1)/w.sum(1)
@torch.inference_mode()
def generate(prompt):
 ids=[bos,user]+tok.encode(prompt).ids+[assistant]
 return tok.decode(model.generate(ids,eos,max_tokens=100))
@torch.inference_mode()
def evaluate():
 output=[]
 for row in dev:
  text=generate(row['prompt']);ok=bool(re.search(r'(?<!\d)'+re.escape(row['value'])+r'(?!\d)',text)) if row['kind']=='time' else row['value'] in text
  output.append(dict(row,generated=text,correct=ok))
 memory=[dict(r,generated=generate(r['prompt'])) for r in anchors]
 return dict(correct=sum(r['correct'] for r in output),total=len(output),memory_correct=sum(r['generated']==r['answer'] for r in memory),memory_total=len(memory),outputs=output,memory=memory)
baseline=evaluate()
assert baseline['memory_correct']==len(anchors), 'Baseline memory check must pass before training'
(R/'baseline.json').write_text(json.dumps(baseline,ensure_ascii=False,indent=2),encoding='utf-8');best=baseline['correct'];optimizer=torch.optim.AdamW(model.parameters(),lr=.0001,weight_decay=.01)
def save(step):
 torch.save(dict(format=cp['format'],config=cp['config'],tokenizer_json=cp['tokenizer_json'],weights=model.state_dict(),step=step),R/'candidate.tmp');(R/'candidate.tmp').replace(R/'candidate.pt')
save(0);start=time.monotonic();history=[]
for step in range(1,401):
 chosen=rng.sample(rows,4);model.train();gold=loss([entry(r) for r in chosen]);wrong=loss([entry(r,True) for r in chosen]);objective=gold.mean()+.3*F.relu(.5+gold-wrong).mean()
 if anchors:objective=objective+loss([entry(r) for r in rng.choices(anchors,k=4)]).mean()
 optimizer.zero_grad(set_to_none=True);objective.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1,error_if_nonfinite=True);optimizer.step()
 if step%25==0:
  state=dict(running=True,step=step,loss=float(objective.detach()),seconds=round(time.monotonic()-start,1));(R/'status.json').write_text(json.dumps(state),encoding='utf-8');print(json.dumps(state),flush=True)
 if step%100==0 or time.monotonic()-start>=600:
  result=evaluate();accepted=result['correct']>=best and result['memory_correct']==len(anchors)
  history.append(dict(step=step,correct=result['correct'],memory_correct=result['memory_correct'],accepted=accepted))
  (R/f'evaluation-{step}.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
  if accepted:best=result['correct'];save(step)
  else:model.load_state_dict(torch.load(R/'candidate.pt',weights_only=True)['weights']);optimizer=torch.optim.AdamW(model.parameters(),lr=.0001,weight_decay=.01)
 if time.monotonic()-start>=600:break
(R/'report.json').write_text(json.dumps(dict(baseline_correct=baseline['correct'],selected_correct=best,development_total=len(dev),preserved_anchor_count=len(anchors),history=history,deployed=False),indent=2),encoding='utf-8')
(R/'status.json').write_text(json.dumps(dict(running=False,completed=True,deployed=False)),encoding='utf-8')
