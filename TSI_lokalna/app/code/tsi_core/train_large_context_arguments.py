from pathlib import Path
import torch,json,random,hashlib,os
from system import TSISystem
from semantic_pointer_training import semantic_pointer_loss
ROOT=Path(__file__).parent;torch.set_num_threads(1);STORE=ROOT/'artifacts/large_context_argument_continuation';OUT=ROOT.parents[1]/'outputs/TSI_DUZA_POJEMNOSC_ARGUMENTY_NAUKA.json'
if STORE.exists() or OUT.exists():raise RuntimeError('Existing continuation inspect notduplicate')
STORE.mkdir();parent=ROOT/'artifacts/context_capacity_comparison/large128/step_50.pt';cp=torch.load(parent,weights_only=True);source=ROOT/'artifacts/best/word_operator_control_50.pt';sha=hashlib.sha256(source.read_bytes()).hexdigest();assert cp['source_sha']==sha;old=TSISystem(source).language;prior=TSISystem(parent).language;m=TSISystem(parent).language
with torch.no_grad():m.expansion_operator.weight.zero_();m.expansion_operator.bias.zero_()
for n,p in m.named_parameters():p.requires_grad_(n.startswith('expansion_') and not n.startswith('expansion_operator.'))
# Preserve all original50 optimizerstates and grouporder, including frozen operator entries.
params=dict(m.named_parameters());opt=torch.optim.AdamW([params[n] for n in cp['trainable_names']],lr=.0005,weight_decay=0);opt.load_state_dict(cp['optimizer']);torch.set_rng_state(cp['torch_rng']);random.setstate(cp['python_rng']);fixed={n:p.detach().clone() for n,p in m.named_parameters() if not p.requires_grad};schedule=torch.load(ROOT/'artifacts/context_capacity_comparison/schedule.pt',weights_only=True);torch.save({'batches':schedule['batches'],'source_sha':sha,'parent_sha':hashlib.sha256(parent.read_bytes()).hexdigest()},STORE/'schedule.pt');checks=[]
initial=dict(cp,weights={k:v.clone() for k,v in m.trainable_state().items()},expansion_operator_frozen=True,source_operator_exact=True,scope='Argument-only continuation initial, learnednewoperatordisabled; no activation');torch.save(initial,STORE/'initial.pt')
for offset,rows in enumerate(schedule['batches'],1):
 step=50+offset;mask=torch.tensor([[True,r['operator'] not in [0,6]] for r in rows]);m.zero_grad();o,p,t=m([r['text'] for r in rows])
 with torch.no_grad():oo,op,ot=old([r['text'] for r in rows]);_,bp,bt=prior([r['text'] for r in rows])
 assert torch.equal(o,oo);targets=op.clone();keep=torch.zeros_like(mask);prior_kept=0
 for j,row in enumerate(rows):
  names=[row['text'][a:b+1] for a,b in [row['spans'][:2],row['spans'][2:]]]
  for k in range(2):
   if not mask[j,k]:continue
   if ot[j][int(op[j,k].argmax())][0]==names[k]:keep[j,k]=True
   elif bt[j][int(bp[j,k].argmax())][0]==names[k]:keep[j,k]=True;targets[j,k]=bp[j,k];prior_kept+=1
 loss=semantic_pointer_loss(p,t,rows,mask)
 if keep.any():loss=loss+.2*torch.nn.functional.kl_div(p[keep].log_softmax(-1),targets[keep].softmax(-1),reduction='batchmean')
 assert torch.isfinite(loss);loss.backward();assert all(v.grad is None or torch.isfinite(v.grad).all() for v in m.parameters());torch.nn.utils.clip_grad_norm_([v for v in m.parameters() if v.requires_grad],1.);opt.step();assert all(torch.isfinite(v).all() for v in m.parameters());assert all(torch.equal(v.detach(),fixed[n]) for n,v in m.named_parameters() if n in fixed)
 entry={'step':step,'argument_loss':float(loss.detach()),'source_and_parent_correct_slots':int(keep.sum()),'parent_new_slots_preserved':prior_kept,'operator_logits_exact_source':True,'frozen_weights_unchanged':True};checks.append(entry);state=dict(cp,weights=m.trainable_state(),optimizer=opt.state_dict(),torch_rng=torch.get_rng_state(),python_rng=random.getstate(),last_batch=rows,step=step,next_index=offset,expansion_operator_frozen=True,source_operator_exact=True,actual_trainable_names=[n for n,v in m.named_parameters() if v.requires_grad],optimizer_param_names=cp['trainable_names'],optimizer_initialization='FULLparent50singleexpansiongroupstatespreservedinclFROZENopentries; freezeopzeros beforeoptload/step; othersresumeLR.0005',parent_checkpoint=str(parent),parent_sha=hashlib.sha256(parent.read_bytes()).hexdigest(),schedule_path=str(STORE/'schedule.pt'),acceptance=entry);tmp=STORE/f'step_{step}.tmp';torch.save(state,tmp);os.replace(tmp,STORE/f'step_{step}.pt')
 if offset%10==0:print(json.dumps(entry),flush=True)
 OUT.write_text(json.dumps({'scope':'USERlargercapacity+separatefunctions: actualargument-onlycontinuation50->100 onexistinglarge128model, notfurtherprobes. KeepoldOPexact, learnonly173568newcontext+514args. AlloldSOURCE/corefrozen; opdeltaZERO/frozen. SameLR/optimizerstates/noresetnewargs orcontext. NativeargCE+sameKL.2 protectsSOURCEcorrectslots, elsepriorlarge50correctslots usingTRAINgoldONLY; no expertselectionatinference. Allstatesatomic. No newTESTlabels/activation.', 'source_sha':sha,'native_parser_parameters':248522,'active_parameters':sum(v.numel() for v in m.parameters() if v.requires_grad),'checks':checks},indent=2),encoding='utf-8')
assert hashlib.sha256(source.read_bytes()).hexdigest()==sha;print('Largeargumentcontinuation100done/sourceoperatorexact/coreunchanged',flush=True)
