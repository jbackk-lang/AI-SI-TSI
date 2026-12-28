from pathlib import Path
import copy,json,hashlib,random
import sympy as s
import torch
from torch import nn
from figure_geometry import geometry,EXAMPLES
from figure_student import FigureReader,LABELS

OUT=Path(__file__).parent/'figure_artifacts_v2'
ROTATIONS=[(1,0),(0,1),(-1,0),(0,-1),(s.Rational(3,5),s.Rational(4,5)),(-s.Rational(4,5),s.Rational(3,5)),(-s.Rational(3,5),-s.Rational(4,5))]
def corpus(seed,n,rotations):
    rng=random.Random(seed);rows=[]
    for name,raw in EXAMPLES.items():
        for _ in range(n):
            co,si=ROTATIONS[rng.choice(rotations)];scale=rng.randint(1,30);dx,dy=rng.randint(-10000,10000),rng.randint(-10000,10000)
            points=[[format(float(scale*(co*x-si*y)+dx),'.6f'),format(float(scale*(si*x+co*y)+dy),'.6f')] for x,y in raw]
            if rng.random()<.5:points.reverse()
            shift=rng.randrange(len(points));points=points[shift:]+points[:shift]
            labels=geometry(points)['classes'];assert set(labels)==set(geometry(raw)['classes'])
            rows.append({'points':points,'labels':labels,'prototype':name})
    rng.shuffle(rows);return rows

def evaluate(model,rows):
    model.eval()
    with torch.no_grad():p=model(torch.tensor([geometry(row['points'])['features'] for row in rows])).sigmoid()
    records=[dict(row,predicted=[label for label,prob in zip(LABELS,probs) if prob>=.5],confidence=min(float(prob if label in row['labels'] else 1-prob) for label,prob in zip(LABELS,probs)),correct={label for label,prob in zip(LABELS,probs) if prob>=.5}==set(row['labels'])) for row,probs in zip(rows,p)]
    return {'n':len(rows),'correct':sum(row['correct'] for row in records),'rows':records}

def main():
    OUT.mkdir(exist_ok=False);torch.set_num_threads(2);torch.manual_seed(161034);rng=random.Random(161034)
    sets={'train':corpus(31,40,[0,1,4]),'dev':corpus(32,12,[2,5]),'reserved':corpus(33,20,[3,6])}
    signatures=[{json.dumps(row['points']) for row in sets[key]} for key in sets]
    assert not signatures[0]&signatures[1] and not signatures[0]&signatures[2] and not signatures[1]&signatures[2]
    protocol={'sets':sets,'selection':'DEV only, final reserved after model selection','scope':'Exact generic predicates from coordinates; network learns multiple figure names. Known shape prototypes and predicate patterns recur; rotations, scale and translation are handled exactly by tools.'}
    (OUT/'protocol.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2),encoding='utf-8')
    model=FigureReader();baseline=evaluate(model,sets['dev']);x=torch.tensor([geometry(row['points'])['features'] for row in sets['train']]);y=torch.tensor([[float(label in row['labels']) for label in LABELS] for row in sets['train']]);optimizer=torch.optim.AdamW(model.parameters(),lr=.006);best=None;key=(-1,);history=[];selected=0
    for step in range(1,801):
        model.train();ix=rng.sample(range(len(y)),64);loss=nn.functional.binary_cross_entropy_with_logits(model(x[ix]),y[ix]);optimizer.zero_grad();loss.backward();optimizer.step()
        if step%50:continue
        score=evaluate(model,sets['dev']);candidate=(score['correct'],sum(row['confidence'] for row in score['rows'] if row['correct']))
        if candidate>key:best=copy.deepcopy(model.state_dict());key=candidate;selected=step
        history.append({'step':step,'dev_correct':score['correct'],'dev_n':score['n']});print(json.dumps(history[-1]),flush=True)
    model.load_state_dict(best);dev=evaluate(model,sets['dev']);reserved=evaluate(model,sets['reserved']);qualified=dev['correct']==dev['n'] and reserved['correct']==reserved['n']
    report={'qualified':qualified,'baseline_dev':baseline['correct'],'dev':dev,'reserved':reserved,'history':history,'selected_step':selected,'scope':protocol['scope']}
    checkpoint=OUT/'reader.pt';torch.save(best,checkpoint);(OUT/'manifest.json').write_text(json.dumps({'qualified':qualified,'sha256':hashlib.sha256(checkpoint.read_bytes()).hexdigest(),'selected_step':selected},indent=2),encoding='utf-8');(OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({'dev':[dev['correct'],dev['n']],'reserved':[reserved['correct'],reserved['n']],'qualified':qualified}),flush=True)
if __name__=='__main__':main()
