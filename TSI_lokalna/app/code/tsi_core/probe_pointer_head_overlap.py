from pathlib import Path
import torch,json,collections
from system import TSISystem
ROOT=Path(__file__).parent;torch.set_num_threads(1);out=ROOT.parents[1]/'outputs/TSI_ARGUMENTY_GLOWY_DIAGNOZA.json'
if out.exists():raise RuntimeError('Audit exists')
rows=torch.load(ROOT/'artifacts/argument_retention_training/rows.pt',weights_only=True)['rows'];model=TSISystem(ROOT/'artifacts/best/word_composition_replay_2050.pt').language;groups={};examples=[]
for start in range(0,len(rows),64):
 batch=rows[start:start+64]
 with torch.no_grad():o,p,t=model([x['text'] for x in batch])
 for j,row in enumerate(batch):
  if row['operator'] in [0,6]:continue
  expected=[]
  for h in [0,2]:
   expected.append(next(i for i,(w,a,b) in enumerate(t[j]) if a==row['spans'][h] and b==row['spans'][h+1]+1))
  actual=p[j].argmax(-1).tolist();same_expected=t[j][expected[0]][0]==t[j][expected[1]][0];correct=all(t[j][actual[h]][0]==t[j][expected[h]][0] for h in [0,1]);dup=t[j][actual[0]][0]==t[j][actual[1]][0];kind='valid_same_correct' if same_expected and correct else 'valid_same_wrong' if same_expected else 'distinct_correct' if correct else 'distinct_wrong_duplicate' if dup else 'distinct_wrong_other';g=groups.setdefault(kind,{'n':0,'gold_rank_top2':0,'gold_rank_top3':0,'first_wrong':0,'second_wrong':0,'head_distribution_overlap_sum':0.0,'gold_probability_sum':0.0});g['n']+=1
  probs=p[j].softmax(-1);g['head_distribution_overlap_sum']+=float(torch.minimum(probs[0],probs[1]).sum());ranks=[int((p[j,h]>p[j,h,expected[h]]).sum())+1 for h in [0,1]];g['gold_rank_top2']+=int(max(ranks)<=2);g['gold_rank_top3']+=int(max(ranks)<=3);g['gold_probability_sum']+=float(probs[0,expected[0]]+probs[1,expected[1]])/2
  for h,key in [(0,'first_wrong'),(1,'second_wrong')]:g[key]+=int(t[j][actual[h]][0]!=t[j][expected[h]][0])
  if not correct and len(examples)<24:examples.append({'TRAINrow':row,'expected_indices':expected,'predicted_indices':actual,'gold_ranks':ranks,'category':kind})
for g in groups.values():g['mean_head_overlap']=g.pop('head_distribution_overlap_sum')/g['n'];g['mean_gold_probability']=g.pop('gold_probability_sum')/g['n']
report={'scope':'READONLY TRAIN pointer diagnostic; gold ranks NOT inference selection/topk solver; same argument allowed; no training','groups':groups,'examples':examples};out.write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8');print(json.dumps(groups),flush=True)
