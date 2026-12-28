from pathlib import Path
import torch,json,random,hashlib,os
from system import TSISystem
from word_relational_residual import WordRelationalResidual
from semantic_pointer_training import semantic_pointer_loss,semantic_pointer_correct
ROOT=Path(__file__).parent;torch.set_num_threads(1);STORE=ROOT/'artifacts/argument_equivariance';OUT=ROOT.parents[1]/'outputs/TSI_ARGUMENTY_EQUIVARIANCE_POROWNANIE.json';schedule=torch.load(STORE/'schedule.pt',weights_only=True);init=torch.load(STORE/'initial.pt',weights_only=True);source=ROOT/'artifacts/best/word_operator_control_50.pt';sha=hashlib.sha256(source.read_bytes()).hexdigest();assert sha==init['source_sha']==schedule['source_sha']
if OUT.exists() or (STORE/'control').exists() or (STORE/'equivariance').exists():raise RuntimeError('Run already started inspect/resume notduplicate')
teacher=TSISystem(source).language;teacher.eval()
def required(rows):return torch.tensor([[True,r['operator'] not in [0,6]] for r in rows])
def evaluate(model,rows):
 flags=[];opflags=[]
 with torch.no_grad():
  for start in range(0,len(rows),64):
   rr=rows[start:start+64];o,p,t=model([r['text'] for r in rr]);flags.extend(semantic_pointer_correct(p,t,rr,required(rr)).tolist());opflags.extend((o.argmax(-1)==torch.tensor([r['operator'] for r in rr])).tolist())
 return {'argument_flags':flags,'operator_flags':opflags,'arguments':sum(flags),'parse':sum(a and b for a,b in zip(flags,opflags))}
baseline=evaluate(teacher,schedule['held_rows']);cache0={k:v.clone() for k,v in teacher.cache.items()};report={'scope':'Bounded30steps2MATCHEDarms, argument-only existingrelationalbranch. ALLoldweights/core frozen; opresidualpermanentlyzero/poolfrozen; new11745encoder+argsparams only. ControlsemanticrequiredargsCE+SOURCEcorrectINDIVIDUALslotKL.2 inclwrong-oprows; experimentaladdsymmstopgradKL.2 on alignedpointerdistributions original/rename(requiredslots). No goldname/bodymaskatinference/dictionary/solver. Sameinit/schedule/RNG/paramlist/freshAdamWlr.001,nodecay; allstepsatomic. Held274rows independentnewnames;50wrappers limitedlength/historicalexposurenotexhaustive, notfinalreadiness. Stopifnoextrabenefitunderretention; no nextweight/LRseries/automaticactivation.', 'source_sha':sha,'baseline':baseline,'arms':{}}
for arm in ['control','equivariance']:
 torch.set_rng_state(init['torch_rng']);random.setstate(schedule['python_rng']);teacher.cache={k:v.clone() for k,v in cache0.items()};m=WordRelationalResidual(teacher.memory);m.load_trainable_state(init['weights']);m.relational_enabled=True;m.cache={k:v.clone() for k,v in cache0.items()}
 for n,p in m.named_parameters():p.requires_grad_(n in init['trainable_names'])
 fixed={n:p.detach().clone() for n,p in m.named_parameters() if not p.requires_grad};opt=torch.optim.AdamW([p for p in m.parameters() if p.requires_grad],lr=.001,weight_decay=0);folder=STORE/arm;folder.mkdir();checks=[]
 for step,item in enumerate(schedule['batches'],1):
  rows=item['rows'];mask=required(rows);m.zero_grad();o,p,t=m([r['text'] for r in rows])
  with torch.no_grad():old_o,old_p,old_t=teacher([r['text'] for r in rows])
  assert torch.equal(o,old_o);argloss=semantic_pointer_loss(p,t,rows,mask);keep=torch.zeros_like(mask)
  for j,row in enumerate(rows):
   names=[row['text'][a:b+1] for a,b in [row['spans'][:2],row['spans'][2:]]]
   for k in range(2):keep[j,k]=bool(mask[j,k]) and old_t[j][int(old_p[j,k].argmax())][0]==names[k]
  loss=argloss
  if keep.any():loss=loss+.2*torch.nn.functional.kl_div(p[keep].log_softmax(-1),old_p[keep].softmax(-1),reduction='batchmean')
  count=item['paired_count'];assert all(len(t[j])==len(t[j+count]) and rows[j]['operator']==rows[j+count]['operator'] for j in range(count));pairmask=mask[:count];left=p[:count][pairmask];right=p[count:2*count][pairmask];consistency=.5*(torch.nn.functional.kl_div(left.log_softmax(-1),right.softmax(-1).detach(),reduction='batchmean')+torch.nn.functional.kl_div(right.log_softmax(-1),left.softmax(-1).detach(),reduction='batchmean'))
  if arm=='equivariance':loss=loss+.2*consistency
  assert torch.isfinite(loss);loss.backward();assert all(z.grad is None or torch.isfinite(z.grad).all() for z in m.parameters());torch.nn.utils.clip_grad_norm_([z for z in m.parameters() if z.requires_grad],1.);opt.step();assert all(torch.isfinite(z).all() for z in m.parameters());assert all(torch.equal(z.detach(),fixed[n]) for n,z in m.named_parameters() if n in fixed);assert not m.relation_operator.weight.count_nonzero() and not m.relation_operator.bias.count_nonzero()
  entry={'step':step,'argument_loss':float(argloss.detach()),'pair_consistency':float(consistency.detach()),'source_correct_slots_protected_by_KL':int(keep.sum()),'frozen_bitwise_unchanged':True};checks.append(entry)
  cp={'model_kind':'word_relational_residual','relational_enabled':True,'argument_only':True,'weights':m.trainable_state(),'optimizer':opt.state_dict(),'torch_rng':torch.get_rng_state(),'python_rng':random.getstate(),'last_batch':rows,'paired_count':count,'step':step,'next_index':step,'source_sha':sha,'base_path':init['base_path'],'base_sha':init['base_sha'],'trainable_names':init['trainable_names'],'schedule_path':str(STORE/'schedule.pt'),'optimizer_initialization':'freshAdamWsinglegroup11745 params encoder+args excludingrelation_operator/pool; freezeALLothers BEFORE optimizerload','acceptance':entry};tmp=folder/f'step_{step}.tmp';torch.save(cp,tmp);os.replace(tmp,folder/f'step_{step}.pt')
  if step%10==0:print(json.dumps({'arm':arm,'check':entry}),flush=True)
 held=evaluate(m,schedule['held_rows']);held['argument_lost']=sum(a and not b for a,b in zip(baseline['argument_flags'],held['argument_flags']));held['argument_gained']=sum(not a and b for a,b in zip(baseline['argument_flags'],held['argument_flags']));assert held['operator_flags']==baseline['operator_flags'];report['arms'][arm]={'checks':checks,'held':held};OUT.write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps({'arm':arm,'held':{k:v for k,v in held.items() if not k.endswith('flags')}}),flush=True)
for step in range(1,31):assert torch.load(STORE/'control'/f'step_{step}.pt',weights_only=True)['last_batch']==torch.load(STORE/'equivariance'/f'step_{step}.pt',weights_only=True)['last_batch']
assert hashlib.sha256(source.read_bytes()).hexdigest()==sha;report['all30_batches_identical']=True;OUT.write_text(json.dumps(report,indent=2),encoding='utf-8');print('Both30 steps/sourceSHA/matchedbatches verified',flush=True)
