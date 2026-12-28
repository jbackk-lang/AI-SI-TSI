"""Select complementary learned models on disclosed development data only."""
from contextual_study import VectorReadout
from full_coverage import *
RUN=HERE/'ensemble_selection_artifacts';DEST=OUT/'ensemble_selection'

def main():
 torch.set_num_threads(1)
 if RUN.exists():raise RuntimeError('Existing ensemble study')
 RUN.mkdir();DEST.mkdir(parents=True)
 p=json.loads((HERE/'polish_contextual_artifacts/protocol.json').read_text(encoding='utf-8'))
 tables=torch.load(HERE/'polish_contextual_artifacts/features.pt',weights_only=True)
 cp=torch.load(HERE/'contextual_blend_retry_artifacts/best.pt',weights_only=True)
 head=VectorReadout(cp['weights']['mean'],cp['weights']['std'],cp['temperature']);head.load_state_dict(cp['weights']);head.eval()
 ep=HERE/'experience_artifacts/best.pt';ecp=torch.load(ep,weights_only=True);experience=DirectRouter(ecp['word_index']);experience.load_state_dict(ecp['weights']);experience.eval()
 rows={s:p[s] for s in ('train','dev','old_dev')};base={s:v['parent']/4 for s,v in tables.items()}
 masks={s:v['parent'].argmax(-1)==v['y'] for s,v in tables.items()};natural=torch.tensor([r['weight']>1 for r in rows['train']])
 residual={};other={}
 with torch.no_grad():
  for s,v in tables.items():
   residual[s]=head(v['x'],v['parent'])-base[s]
   parts=[]
   for start in range(0,len(rows[s]),32):parts.append(experience.run([r['text'] for r in rows[s][start:start+32]])[0])
   other[s]=torch.cat(parts)/4-base[s]
 save_json(RUN/'protocol.json',dict(source_protocol='polish_contextual_artifacts',contextual_checkpoint=str(HERE/'contextual_blend_retry_artifacts/best.pt'),experience_checkpoint=str(ep),grid='alpha,beta in 0..1 step.05, alpha+beta<=1; correction mixtures, selection by disclosed DEV with no source-correct DEV/natural TRAIN/old DEV losses.',final_opened=False,starting_active=p['starting_active']))
 torch.save(dict(base=base,residual=residual,other=other),RUN/'logits.pt')
 best=None;eligible=[]
 for ai in range(21):
  for bi in range(21-ai):
   a=ai/20;b=bi/20;z={s:base[s]+a*residual[s]+b*other[s] for s in tables};correct={s:z[s].argmax(-1)==v['y'] for s,v in tables.items()}
   losses={s:int((masks[s]&~c&(natural if s=='train' else torch.ones_like(c))).sum()) for s,c in correct.items()}
   if any(losses.values()):continue
   key=(int(correct['dev'].sum()),-float(nn.functional.cross_entropy(z['dev'],tables['dev']['y'])))
   eligible.append(dict(alpha=a,beta=b,dev=key[0],ce=-key[1]))
   if best is None or key>best[0]:best=(key,a,b)
 key,a,b=best
 torch.save(dict(kind='LearnedEnsemble',alpha=a,beta=b,temperature=4,contextual=cp,experience_checkpoint=str(ep),experience_sha256=sha(ep),source_manager=p['starting_active']),RUN/'best.pt')
 save_json(DEST/'report.json',dict(status='development_gate_met_final_deferred' if key[0]>=54 else 'development_gate_not_met',dev_correct=key[0],dev_n=60,alpha=a,beta=b,eligible=eligible,final_opened=False,activated=False))
 print(json.dumps(dict(dev=key[0],alpha=a,beta=b)),flush=True)

if __name__=='__main__':main()
