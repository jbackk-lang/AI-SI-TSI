"""Frozen synthetic course, then a distinct exam and the known ZPE target set."""
import sys,json,random,hashlib,time
from pathlib import Path
HERE=Path(__file__).parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(HERE));sys.path.insert(0,str(ROOT/'code/manager'))
from geometry_relation_reader import frame,masked,classify,teach
from continuous_reader import features,DIM

import argparse
parser=argparse.ArgumentParser();parser.add_argument('--output',default=str(ROOT/'runtime/geometry-candidate'));args=parser.parse_args()
OUT=Path(args.output);OUT.mkdir(parents=True,exist_ok=True)
zpe=json.loads((HERE/'geometry_relation_artifacts/zpe-cases.json').read_text(encoding='utf-8'))['cases']
reserved={masked(row['text']) for row in zpe}
subjects={
 'radius':['promień okręgu','każdy promień okręgu','promień tego koła','każdy promień danego koła','promień tego samego okręgu'],
 'diameter':['średnica okręgu','każda średnica okręgu','średnica tego koła','każda średnica danego koła','średnica tego samego okręgu'],
 'chord':['cięciwa okręgu','każda cięciwa okręgu','cięciwa tego koła','każda cięciwa danego koła','cięciwa tego samego okręgu']}
objects={
 'radius':['promienia okręgu','promienia koła','jego promienia','promienia tego samego koła','promienia danego okręgu'],
 'diameter':['średnicy okręgu','średnicy koła','jego średnicy','średnicy tego samego koła','średnicy danego okręgu'],
 'chord':['cięciwy okręgu','cięciwy koła','jego cięciwy','cięciwy tego samego koła','cięciwy danego okręgu']}
groups={}
def add(text,label):
 key=masked(text)
 if key in reserved:return
 assert frame(text)['label']==label,(text,label,frame(text))
 groups.setdefault(label,{})[key]=text
for subject in subjects:
 for object_ in objects:
  for relation in ['longer','shorter']:
   stem=['dłuższ','większ'] if relation=='longer' else ['krótsz','mniejsz']
   for a in subjects[subject]:
    for b in objects[object_]:
     for adjective in [s+('y' if subject=='radius' else 'a') for s in stem]:
      for factor in ['', 'dwa razy ', 'trzy razy ', 'cztery razy ']:
       for connector in ['od']:add(f'Czy {a} jest {factor}{adjective} {connector} {b}?',subject+'|'+relation+'|'+object_)
plurals={'radius':'promienie','diameter':'średnice','chord':'cięciwy'}
for kind,noun in plurals.items():
 for subject in [f'wszystkie {noun} okręgu',f'dowolne dwa {noun} tego koła',f'każde dwa {noun} jednego okręgu',f'wszystkie {noun} koła',f'dowolne dwa {noun} tego samego okręgu']:
  for predicate in ['mają taką samą długość','mają równe długości','są równej długości','są odcinkami jednakowej długości','są jednakowo długie','mają jednakową długość']:
   add(f'Czy {subject} {predicate}?',kind+'|uniform|'+kind)
rng=random.Random(7163);training=[];holdout=[]
for label,bucket in sorted(groups.items()):
 items=sorted(bucket.items());rng.shuffle(items)
 assert len(items)>=25,(label,len(items))
 for split,selected in [('holdout',items[:10]),('training',items[10:40])]:
  for key,text in selected:
   row={'id':hashlib.sha256(text.encode()).hexdigest()[:24],'text':text,'masked':key,'label':label,
        'words':sorted(set(__import__('re').findall('[a-z]+',key))),'expected':label,'truth':teach(frame(text))['truth']}
   (training if split=='training' else holdout).append(row)
assert not {r['masked'] for r in training}&{r['masked'] for r in holdout}
assert not reserved&{r['masked'] for r in training+holdout}
# A fresh final exam, outside both splits exposed in the first failed attempt.
old_masks={r['masked'] for r in training+holdout}
fresh=[]
for label,bucket in sorted(groups.items()):
 unused=[(key,text) for key,text in sorted(bucket.items()) if key not in old_masks]
 if '|uniform|' in label:
  kind=label.split('|')[0];noun=plurals[kind]
  for subj in [f'wszystkie {noun} danego okręgu',f'wszystkie {noun} tego samego koła']:
   for predicate in ['mają taką samą długość','mają równe długości','są równej długości','są odcinkami jednakowej długości','są jednakowo długie']:
    text=f'Czy {subj} {predicate}?';unused.append((masked(text),text))
 rng.shuffle(unused)
 for key,text in unused[:10]:
  assert frame(text)['label']==label
  fresh.append({'id':hashlib.sha256(text.encode()).hexdigest()[:24],'text':text,'masked':key,'label':label,'truth':teach(frame(text))['truth']})
assert len(fresh)==210 and not {r['masked'] for r in fresh}&old_masks
negative=[
 'Czy promień innego okręgu jest dwa razy krótszy od średnicy okręgu?',
 'Czy promień okręgu nie jest dwa razy dłuższy od średnicy okręgu?',
 'Czy promień okręgu jest dwa razy krótszy od średnicy okręgu albo cięciwy?',
 'Czy wszystkie promienie i cięciwy okręgu są jednakowej długości?',
 'Czy promień okręgu jest dwa razy krótszy od średnicy okręgu jeśli pole wynosi 9?',
 'Czy promień okręgu jest 2 razy krótszy od średnicy 5?',
 'Czy promień okręgu jest krótszy od średnicy okręgu i większy od cięciwy?',
 'Czy średnica okręgu jest promieniem?',
]
protocol={'schema':'tsi.geometry_relation_protocol/1','train':len(training),'holdout':len(holdout),
 'source':'https://zpe.gov.pl/a/kola-i-okregi/DKZd9Hdak','source_questions':6,
 'source_set_is_known_acceptance_test':True,'source_excluded_from_training':True,
 'split_group':'complete wording with numeric factor masked','seed':7163,
 'policy':{'minimum_holdout_coverage':.95,'wrong_accepted':0,'zpe_required':6,'negative_answers':0},
 'learner':'2048 hashed character/word features, 64 tanh hidden units, softmax, up to 800 Adam steps; stop on training confidence .995 only',
 'first_attempt':'Linear candidate failed; old exam becomes development. Additional final 210 never used before this fit.',
 'teacher':'typed interval relations r>0, d=2r, 0<c<=d; teacher does not read the whole sentence',
 'limits':'Controlled descriptions of lengths within one circle; known target, synthetic exam, not a claim of broad geometry understanding.'}
for name,value in [('protocol.json',protocol),('training.json',training),('development.json',holdout),('holdout.json',fresh),('negative.json',negative)]:
 (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'frozen_protocol':protocol}),flush=True)
def fit_geometry(rows):
 import torch
 torch.set_num_threads(1);g=torch.Generator().manual_seed(7163)
 labels=sorted({r['label'] for r in rows});x=torch.zeros((len(rows),DIM));y=torch.tensor([labels.index(r['label']) for r in rows])
 for i,row in enumerate(rows):
  for j,value in features(row['masked']).items():x[i,j]=value
 hidden=(torch.randn((64,DIM),generator=g)*.03).requires_grad_();hb=torch.zeros(64,requires_grad=True)
 weight=(torch.randn((len(labels),64),generator=g)*.03).requires_grad_();bias=torch.zeros(len(labels),requires_grad=True)
 optimizer=torch.optim.Adam([hidden,hb,weight,bias],lr=.025)
 for step in range(800):
  optimizer.zero_grad();logits=torch.tanh(x@hidden.T+hb)@weight.T+bias
  loss=torch.nn.functional.cross_entropy(logits,y);loss.backward();optimizer.step()
  if step%20==0:
   p=logits.detach().softmax(-1);correct=(p.argmax(-1)==y).all();minimum=float(p[torch.arange(len(y)),y].min())
   if correct and minimum>=.995:break
 return {'schema':'tsi.geometry_relation_reader/1','labels':labels,'weights':weight.detach().tolist(),'bias':bias.detach().tolist(),
  'hidden_weights':hidden.detach().tolist(),'hidden_bias':hb.detach().tolist(),
  'vocabulary':sorted(set().union(*(set(r['words']) for r in rows))), 'training_steps':step+1,'training_minimum_confidence':minimum}
started=time.monotonic();model=fit_geometry(training)
raw=json.dumps(model,ensure_ascii=False).encode();(OUT/'model.json').write_bytes(raw)
manifest={'qualified':True,'sha256':hashlib.sha256(raw).hexdigest(),'version':hashlib.sha256(raw).hexdigest()[:16]}
(OUT/'manifest.json').write_text(json.dumps(manifest),encoding='utf-8')
control=OUT/'control.json';control.write_text('{"enabled":true}',encoding='utf-8')
def evaluate(rows):
 results=[]
 for row in rows:
  result=classify(row['text'],OUT,control)
  results.append({'id':row.get('id'),'text':row['text'],'answered':bool(result),
   'correct':bool(result and result['truth']==row.get('truth',row.get('expected_truth')) and (not row.get('label') or result['frame']['subject']+'|'+('uniform' if result['frame']['relation']=='uniform' else result['frame']['relation'])+'|'+result['frame']['object']==row['label'])),
   'truth':result['truth'] if result else None,'confidence':result['confidence'] if result else None})
 return results
train_result=evaluate(training);dev=evaluate(holdout);exam=evaluate(fresh);external=evaluate(zpe)
negatives=[t for t in negative if classify(t,OUT,control)]
report={'train':len(training),'training_correct':sum(r['correct'] for r in train_result),
 'holdout':len(exam),'holdout_correct':sum(r['correct'] for r in exam),'holdout_answered':sum(r['answered'] for r in exam),
 'holdout_wrong_accepted':sum(r['answered'] and not r['correct'] for r in exam),
 'development_correct':sum(r['correct'] for r in dev),'development_total':len(dev),
 'training_steps':model['training_steps'],'training_minimum_confidence':model['training_minimum_confidence'],
 'zpe_correct':sum(r['correct'] for r in external),'zpe_total':6,'zpe_results':external,
 'negative_false_answers':negatives,'elapsed_seconds':time.monotonic()-started,'known_source_acceptance_test':True}
qualified=report['holdout_correct']/report['holdout']>=.95 and not report['holdout_wrong_accepted'] and report['zpe_correct']==6 and not negatives and report['training_correct']==len(training)
manifest.update(qualified=qualified,results={k:v for k,v in report.items() if k!='zpe_results'})
(OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
(OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'qualified':qualified,'report':report},ensure_ascii=False),flush=True)
if not qualified:sys.exit(2)
