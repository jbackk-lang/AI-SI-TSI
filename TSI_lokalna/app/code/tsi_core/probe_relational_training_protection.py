from pathlib import Path
from collections import Counter
import torch,json,hashlib
from system import TSISystem
from word_relational_residual import WordRelationalResidual
from semantic_pointer_training import semantic_pointer_correct
ROOT=Path(__file__).parent;torch.set_num_threads(1);OUT=ROOT.parents[1]/'outputs/TSI_RELACJE_OCHRONA_TRENING_AUDYT.json'
if OUT.exists():raise RuntimeError('Existing completed audit')
schedule=torch.load(ROOT/'artifacts/relational_comparison/schedule.pt',weights_only=True);core=TSISystem(ROOT/'artifacts/best/word_operator_control_50.pt');teacher=core.language;rows={};occurrences=Counter()
for batch in schedule['batches']:
 for r in batch:rows.setdefault(r['text'],r);occurrences[r['text']]+=1
rows=list(rows.values());teacher_flags=[];source_logits=[];source_p=[];margins=[]
def required(rr):return torch.tensor([[True,r['operator'] not in [0,6]] for r in rr])
with torch.no_grad():
 for start in range(0,len(rows),64):
  rr=rows[start:start+64];o,p,t=teacher([r['text'] for r in rr]);good=(o.argmax(-1)==torch.tensor([r['operator'] for r in rr]))&semantic_pointer_correct(p,t,rr,required(rr));teacher_flags.extend(good.tolist())
  for j,r in enumerate(rr):
   source_logits.append(o[j].clone());source_p.append(p[j,:,:len(t[j])].clone());wrong=o[j].clone();wrong[r['operator']]=-1e4;margins.append(float(o[j,r['operator']]-wrong.max()))
index={r['text']:i for i,r in enumerate(rows)};activation=[]
for step,batch in enumerate(schedule['batches'],1):
 replay=[r for r in batch if 'position' not in r];new=[r for r in batch if 'position' in r];activation.append(dict(step=step,n=len(batch),protected=sum(teacher_flags[index[r['text']]] for r in batch),replay_n=len(replay),replay_protected=sum(teacher_flags[index[r['text']]] for r in replay),new_n=len(new),new_protected=sum(teacher_flags[index[r['text']]] for r in new)))
coverage={}
for r,protected in zip(rows,teacher_flags):
 cohort='new' if 'position' in r else 'replay';key=cohort+'/'+r['group']+'/op'+str(r['operator']);v=coverage.setdefault(key,dict(unique=0,exposures=0,protected_unique=0));v['unique']+=1;v['exposures']+=occurrences[r['text']];v['protected_unique']+=protected
arms={}
for arm in ['token_local','relational']:
 cp=torch.load(ROOT/'artifacts/relational_comparison'/arm/'step_50.pt',weights_only=True);model=WordRelationalResidual(teacher.memory);model.load_trainable_state(cp['weights']);model.relational_enabled=cp['relational_enabled'];model.eval();flags=[];ops=[];args=[];kl=[]
 with torch.no_grad():
  for start in range(0,len(rows),64):
   rr=rows[start:start+64];o,p,t=model([r['text'] for r in rr]);of=o.argmax(-1)==torch.tensor([r['operator'] for r in rr]);af=semantic_pointer_correct(p,t,rr,required(rr));ops.extend(of.tolist());args.extend(af.tolist());flags.extend((of&af).tolist())
   for j,r in enumerate(rr):
    i=start+j;kl.append(float(torch.nn.functional.kl_div(o[j].log_softmax(-1),source_logits[i].softmax(-1),reduction='sum')))
 groups={}
 for cohort in ['new','replay','all']:
  ids=[i for i,r in enumerate(rows) if cohort=='all' or ('new' if 'position' in r else 'replay')==cohort];protected=[i for i in ids if teacher_flags[i]];lost=[i for i in protected if not flags[i]]
  groups[cohort]=dict(n=len(ids),source_correct=len(protected),candidate_correct=sum(flags[i] for i in ids),protected_lost=len(lost),gained=sum(not teacher_flags[i] and flags[i] for i in ids),protected_op_lost=sum(not ops[i] for i in protected),protected_arg_lost=sum(not args[i] for i in protected),mean_protected_op_KL=sum(kl[i] for i in protected)/max(1,len(protected)),lost_source_op_margin_mean=sum(margins[i] for i in lost)/max(1,len(lost)))
 arms[arm]=groups
report=dict(scope='READONLY actual consumed TRAIN protection audit. Sourcecorrect opANDrequiredargs same onlineTRAIN mask as training. No testnames/gold/parameter changes. SoftKL coefficient.2 never guarantees argmax preservation. Coverage labels are generator groups, not proof all historicalframes covered.',unique_rows=len(rows),total_exposures=sum(occurrences.values()),activation_by_step=activation,coverage=coverage,arms=arms,source_sha=schedule['source_sha'])
OUT.write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(dict(unique_rows=len(rows),total_exposures=sum(occurrences.values()),protection_exposures=sum(x['protected'] for x in activation),replay_protection_exposures=sum(x['replay_protected'] for x in activation),arms=arms)),flush=True)
