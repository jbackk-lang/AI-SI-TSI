from pathlib import Path
import torch,json,random,hashlib,os
from system import TSISystem
from word_relational_residual import WordRelationalResidual
from semantic_pointer_training import semantic_pointer_loss,semantic_pointer_correct
ROOT=Path(__file__).parent;torch.set_num_threads(1);STORE=ROOT/'artifacts/relational_comparison';OUT=ROOT.parents[1]/'outputs/TSI_RELACJE_POROWNANIE.json'
if STORE.exists() or OUT.exists():raise RuntimeError('Existing run; inspect not duplicate')
STORE.mkdir();oldstore=ROOT/'artifacts/local_argument_comparison';cache=torch.load(oldstore/'schedule.pt',weights_only=True);source=ROOT/'artifacts/best/word_operator_control_50.pt';sha=hashlib.sha256(source.read_bytes()).hexdigest();init=torch.load(ROOT/'artifacts/relational_transfer/initial.pt',weights_only=True);basecp=torch.load(source,weights_only=True);assert sha==init['source_sha']==cache['source_sha'];teacher=TSISystem(source).language;teacher.eval();held=cache['held_rows'];batches=[torch.load(oldstore/'shared_local'/f'step_{step}.pt',weights_only=True)['last_batch'] for step in range(1,51)];torch.save(dict(batches=batches,held_rows=held,train_names=cache['train_names'],held_names=cache['held_names'],source_sha=sha,torch_rng=init['torch_rng']),STORE/'schedule.pt');(STORE/'training_names_seen.json').write_text(json.dumps(cache['train_names']),encoding='utf-8')
def required(rows):return torch.tensor([[True,r['operator'] not in [0,6]] for r in rows])
def evaluate(model,rows):
 argflags=[];exact=[];opflags=[];duplicates=0
 with torch.no_grad():
  for start in range(0,len(rows),64):
   rr=rows[start:start+64];o,p,t=model([r['text'] for r in rr]);af=semantic_pointer_correct(p,t,rr,required(rr));of=o.argmax(-1)==torch.tensor([r['operator'] for r in rr]);argflags.extend(af.tolist());opflags.extend(of.tolist());exact.extend((af&of).tolist())
   for j,r in enumerate(rr):
    if r['operator'] not in [0,6] and not r.get('same_argument',False):
     pred=p[j].argmax(-1);duplicates+=t[j][int(pred[0])][0]==t[j][int(pred[1])][0]
 return dict(n=len(rows),operator=sum(opflags),arguments=sum(argflags),exact=sum(exact),duplicate_distinct_binary=duplicates,argflags=argflags,exactflags=exact)
baseline=evaluate(teacher,held);reports={}
for arm in ['token_local','relational']:
 torch.set_rng_state(init['torch_rng']);model=WordRelationalResidual(teacher.memory);model.load_trainable_state(init['weights']);model.relational_enabled=arm=='relational'
 for n,p in model.named_parameters():p.requires_grad_(n.startswith('relation_') and (arm=='relational' or not n.startswith(('relation_qkv.','relation_output.','relation_relative'))))
 trainable=[n for n,p in model.named_parameters() if p.requires_grad];frozen={n:p.detach().clone() for n,p in model.named_parameters() if not p.requires_grad};opt=torch.optim.AdamW([p for p in model.parameters() if p.requires_grad],lr=.001,weight_decay=0);folder=STORE/arm;folder.mkdir();checks=[]
 for step,batch in enumerate(batches,1):
  text=[r['text'] for r in batch];gold=torch.tensor([r['operator'] for r in batch]);mask=required(batch);model.zero_grad();o,p,t=model(text)
  with torch.no_grad():old_o,old_p,old_t=teacher(text);keep=(old_o.argmax(-1)==gold)&semantic_pointer_correct(old_p,old_t,batch,mask)
  op_loss=torch.nn.functional.cross_entropy(o,gold);arg_loss=semantic_pointer_loss(p,t,batch,mask);loss=op_loss+arg_loss
  if keep.any():
   slots=mask&keep[:,None];loss=loss+.2*(torch.nn.functional.kl_div(o[keep].log_softmax(-1),old_o[keep].softmax(-1),reduction='batchmean')+torch.nn.functional.kl_div(p[slots].log_softmax(-1),old_p[slots].softmax(-1),reduction='batchmean'))
  assert torch.isfinite(loss);loss.backward();assert all(z.grad is None or torch.isfinite(z.grad).all() for z in model.parameters());opt.step();assert all(torch.isfinite(z).all() for z in model.parameters());assert all(torch.equal(z.detach(),frozen[n]) for n,z in model.named_parameters() if n in frozen)
  state=dict(model_kind='word_relational_residual',relational_enabled=model.relational_enabled,weights=model.trainable_state(),optimizer=opt.state_dict(),torch_rng=torch.get_rng_state(),python_rng=random.getstate(),last_batch=batch,step=step,next_index=step,source_sha=sha,base_path=basecp['base_path'],base_sha=basecp['base_sha'],schedule_path=str(STORE/'schedule.pt'),trainable_names=trainable,optimizer_initialization='fresh AdamW BOTHlr.001/no decay; active12008 relational vs7751tokenlocal, nominal12008both',frozen_weights_bitwise_unchanged=True)
  tmp=folder/f'step_{step}.tmp';torch.save(state,tmp);os.replace(tmp,folder/f'step_{step}.pt')
  if step%10==0:
   metrics=evaluate(model,held);af=metrics.pop('argflags');ef=metrics.pop('exactflags');metrics.update(arg_lost=sum(a and not b for a,b in zip(baseline['argflags'],af)),arg_gained=sum(not a and b for a,b in zip(baseline['argflags'],af)),parse_lost=sum(a and not b for a,b in zip(baseline['exactflags'],ef)),parse_gained=sum(not a and b for a,b in zip(baseline['exactflags'],ef)));checks.append(dict(step=step,operator_loss=float(op_loss.detach()),argument_loss=float(arg_loss.detach()),held=metrics));print(json.dumps(dict(arm=arm,check=checks[-1])),flush=True)
 reports[arm]=dict(active_parameters=sum(z.numel() for z in model.parameters() if z.requires_grad),checks=checks)
for step in range(1,51):assert torch.load(STORE/'token_local'/f'step_{step}.pt',weights_only=True)['last_batch']==torch.load(STORE/'relational'/f'step_{step}.pt',weights_only=True)['last_batch']
assert hashlib.sha256(source.read_bytes()).hexdigest()==sha
OUT.write_text(json.dumps(dict(scope='Bounded50 fulltextRELATIONAL vsattentiondisabledtokenlocal. Sameinitialweights/data/source/freshopts; activecapacitydiff andinteraction+relativeposition, NOTpureattention/equalcapacity. Alloldweights/base frozen, existinglexicalvectorsdetached. Freshheldnames456sameframes NOTfinalindependent wholeframe test. OperatorCE+semanticrequiredargsCE+correctsourcegenuineTRAINKL.2. No gold boundary/rules at inference; no activation. CorrectexplicitWordRelationalResidual and relational_enabled cp flag required; SYSTEMdoesnotdispatch.',source_sha=sha,baseline={k:v for k,v in baseline.items() if not k.endswith('flags')},arms=reports,all50batches_identical=True),indent=2),encoding='utf-8')
