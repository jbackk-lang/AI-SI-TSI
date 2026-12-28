import copy,hashlib,json,random
from pathlib import Path
import torch
from torch import nn
import sympy as s
from angle_relations import RelationReader,LABELS,predicates,teacher

OUT=Path(__file__).parent/'angle_relation_artifacts'

def corpus(seed,n,unit):
    rng=random.Random(seed);rows=[]
    for expected in LABELS:
        for index in range(n):
            if expected in LABELS[:7] or expected=='invalid' and index%2==0:
                a={'zerowy':0,'ostry':rng.randint(1,89),'prosty':90,'rozwarty':rng.randint(91,179),'półpełny':180,'wklęsły':rng.randint(181,359),'pełny':360,'invalid':rng.choice([-1,361])}[expected]
                if unit=='deg':value=str(a)
                elif unit=='gon':value=str(s.Rational(a)*10/9) if a%9==0 else format(a*10/9,'.6f')
                else:
                    fraction=s.Rational(a,180);value=f'{fraction.p}*pi/{fraction.q}'
                # Gon examples use finite decimals; avoid rounding exact boundaries.
                if unit=='gon' and '/' in value:value=str(float(s.Rational(value)))[:9]
                request={'task':'angle','value':value,'unit':unit}
            else:
                ax,ay=rng.randint(-10000,10000),rng.randint(-10000,10000);ux,uy=rng.randint(1,100),rng.randint(1,100);k=rng.randint(1,9);t=rng.randint(1,9)
                a=[ax,ay];b=[ax+ux,ay+uy]
                if expected=='parallel':c=[ax-uy*t,ay+ux*t];v=[ux*k,uy*k]
                elif expected=='coincident':c=[ax+ux*t,ay+uy*t];v=[ux*k,uy*k]
                elif expected=='perpendicular':c=[ax+t,ay-t];v=[-uy*k,ux*k]
                elif expected=='intersecting':c=[ax+t,ay-t];v=[ux-uy*k,uy+ux*k]
                else:c=[ax,ay];v=[0,0]
                d=[c[0]+v[0],c[1]+v[1]]
                if rng.random()<.5:a,b=b,a
                if rng.random()<.5:c,d=d,c
                request={'task':'line_relation','a':a,'b':b,'c':c,'d':d}
            assert teacher(request)==expected,(request,expected,teacher(request))
            rows.append({'request':request,'label':expected})
    rng.shuffle(rows);return rows

def evaluate(model,rows):
    model.eval()
    with torch.no_grad():p=model(torch.stack([predicates(row['request']) for row in rows])).softmax(-1)
    records=[dict(row,predicted=LABELS[int(prob.argmax())],confidence=float(prob.max()),correct=LABELS[int(prob.argmax())]==row['label']) for row,prob in zip(rows,p)]
    return {'n':len(rows),'correct':sum(row['correct'] for row in records),'rows':records}

def main():
    OUT.mkdir(exist_ok=True)
    if (OUT/'reader.pt').exists():raise RuntimeError('Nie nadpisuj ukończonego eksperymentu.')
    torch.set_num_threads(2);torch.manual_seed(17102026);rng=random.Random(17102026)
    sets={'train':corpus(11,40,'deg'),'dev':corpus(12,12,'gon'),'reserved':corpus(13,20,'rad')}
    serialized=[{json.dumps(row['request'],sort_keys=True) for row in sets[key]} for key in sets]
    assert not serialized[0]&serialized[1] and not serialized[0]&serialized[2] and not serialized[1]&serialized[2]
    protocol={'sets':sets,'selection':'DEV only; reserved once after selection','scope':'Generic exact predicates computed by tools, network learns relation names. Raw requests differ between sets; predicate patterns necessarily overlap. Units converted exactly by the tool, not learned by the network.'}
    (OUT/'protocol.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2),encoding='utf-8')
    model=RelationReader();baseline=evaluate(model,sets['dev']);x=torch.stack([predicates(row['request']) for row in sets['train']]);y=torch.tensor([LABELS.index(row['label']) for row in sets['train']]);optimizer=torch.optim.AdamW(model.parameters(),lr=.006);best=None;key=(-1,-1);history=[];step_selected=0
    for step in range(1,801):
        model.train();ix=rng.sample(range(len(y)),64);loss=nn.functional.cross_entropy(model(x[ix]),y[ix]);optimizer.zero_grad();loss.backward();optimizer.step()
        if step%50:continue
        dev=evaluate(model,sets['dev']);score=(dev['correct'],sum(row['confidence'] for row in dev['rows'] if row['correct']))
        if score>key:key=score;best=copy.deepcopy(model.state_dict());step_selected=step
        history.append({'step':step,'dev_correct':dev['correct'],'dev_n':dev['n']});print(json.dumps(history[-1]),flush=True)
    model.load_state_dict(best);dev=evaluate(model,sets['dev']);reserved=evaluate(model,sets['reserved']);qualified=dev['correct']==dev['n'] and reserved['correct']==reserved['n']
    report={'qualified':qualified,'baseline_dev':baseline['correct'],'dev_correct':dev['correct'],'dev_n':dev['n'],'reserved_correct':reserved['correct'],'reserved_n':reserved['n'],'dev':dev,'reserved':reserved,'history':history,'selected_step':step_selected,'scope':protocol['scope']}
    report['train_unique_n']=len({json.dumps(row['request'],sort_keys=True) for row in sets['train']})
    for name,score in (('dev',dev),('reserved',reserved)):
        unique={json.dumps(row['request'],sort_keys=True):row for row in score['rows']}
        report[name+'_unique_n']=len(unique);report[name+'_unique_correct']=sum(row['correct'] for row in unique.values())
    checkpoint=OUT/'reader.pt';torch.save(best,checkpoint);(OUT/'manifest.json').write_text(json.dumps({'qualified':qualified,'sha256':hashlib.sha256(checkpoint.read_bytes()).hexdigest(),'selected_step':step_selected},indent=2),encoding='utf-8');(OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({key:report[key] for key in ('qualified','dev_correct','dev_n','reserved_correct','reserved_n')}),flush=True)

if __name__=='__main__':main()
