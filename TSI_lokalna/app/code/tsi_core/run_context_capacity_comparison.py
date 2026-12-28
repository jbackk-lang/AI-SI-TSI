from pathlib import Path
import torch,json,random,hashlib,os
from system import TSISystem
from word_context_expansion import WordContextExpansion
from semantic_pointer_training import semantic_pointer_loss,semantic_pointer_correct
ROOT=Path(__file__).parent;torch.set_num_threads(1);STORE=ROOT/'artifacts/context_capacity_comparison';OUT=ROOT.parents[1]/'outputs/TSI_POJEMNOSC_KONTEKST_POROWNANIE.json'
if STORE.exists() or OUT.exists():raise RuntimeError('Existing capacityrun inspect notduplicate')
STORE.mkdir();source=ROOT/'artifacts/best/word_operator_control_50.pt';sha=hashlib.sha256(source.read_bytes()).hexdigest();basecp=torch.load(source,weights_only=True);teacher=TSISystem(source).language;teacher.eval();data=torch.load(ROOT/'artifacts/argument_equivariance/schedule.pt',weights_only=True);cache=torch.load(ROOT/'artifacts/expanded_protection_cache/cache.pt',weights_only=True);rng=random.Random(529183746);batches=[x['rows'] for x in data['batches']]
for _ in range(20):
 pairs=rng.sample(data['train_pairs'],16);batches.append([x['original'] for x in pairs]+[x['renamed'] for x in pairs]+rng.sample([e['row'] for e in cache['examples']],32))
assert len(batches)==50;torch.manual_seed(519283746);initialrng=torch.get_rng_state();pyinitial=rng.getstate();torch.save({'batches':batches,'source_sha':sha,'torch_rng':initialrng,'python_rng':pyinitial,'held_diagnostic_rows':data['held_rows']},STORE/'schedule.pt');seen=json.loads((ROOT/'artifacts/argument_equivariance/training_names_seen.json').read_text());(STORE/'training_names_seen.json').write_text(json.dumps(seen,ensure_ascii=False),encoding='utf-8');report={'scope':'USERexplicitcapacityincrease: additionalrecurrentlanguagebranch128perdirection vs64control; frozenSOURCE72641/coreMEMORYLOGIC, allnewheadszerosfunctionpreserving. Existingtrained64GRUblockcopiedinto newbranch, largerextraunitsrandom/oldblockincomingcrossweightszero; activecapacitydiff, notpureproofwidthcausality. Same50batches64rows/source/initfunction/freshAdamWlr.0005,nodecay. NativeoperatorCE+semanticrequiredargsCE+SOURCEcorrectop/individualargsTRAINKL.2. No consistencyaux/goldatinference/name/bodymask/solver. Everyupdateatomic/finite/frozen/sourceSHA. Previouslyrevealedheld274 usedDIAGNOSTIConly, mustNEWfreshexam+oldretentionbeforecandidatejudgment. Noautomaticactivation/sourcebestpreserved.', 'source_sha':sha,'arms':{}};teacher_cache0={k:v.clone() for k,v in teacher.cache.items()}
def required(rows):return torch.tensor([[True,r['operator'] not in [0,6]] for r in rows])
def evaluate(model,rows):
 flags=[];args=[];ops=[]
 with torch.no_grad():
  for start in range(0,len(rows),64):
   rr=rows[start:start+64];o,p,t=model([r['text'] for r in rr]);af=semantic_pointer_correct(p,t,rr,required(rr));of=o.argmax(-1)==torch.tensor([r['operator'] for r in rr]);flags.extend((af&of).tolist());args.extend(af.tolist());ops.extend(of.tolist())
 return {'n':len(rows),'parse':sum(flags),'arguments':sum(args),'operator':sum(ops),'parse_flags':flags,'argument_flags':args}
for arm,width in [('small64',64),('large128',128)]:
 torch.set_rng_state(initialrng);random.setstate(pyinitial);teacher.cache={k:v.clone() for k,v in teacher_cache0.items()};m=WordContextExpansion(teacher.memory,width);m.load_source(teacher.trainable_state());m.cache={k:v.clone() for k,v in teacher.cache.items()}
 for n,p in m.named_parameters():p.requires_grad_(n.startswith('expansion_'))
 fixed={n:p.detach().clone() for n,p in m.named_parameters() if not p.requires_grad};folder=STORE/arm;folder.mkdir();initial={k:v.clone() for k,v in m.trainable_state().items()};checkrows=batches[0]
 with torch.no_grad():a,p,t=teacher([r['text'] for r in checkrows]);m.cache={k:v.clone() for k,v in teacher.cache.items()};o,q,u=m([r['text'] for r in checkrows]);assert torch.equal(a,o) and torch.equal(p,q)
 native=sum(p.numel() for n,p in m.named_parameters() if not n.startswith('memory.'));active=sum(p.numel() for p in m.parameters() if p.requires_grad);initcp={'model_kind':'word_context_expansion','expansion_width':width,'weights':initial,'base_path':basecp['base_path'],'base_sha':basecp['base_sha'],'source_sha':sha,'torch_rng':torch.get_rng_state(),'source_initial_logits_exact':True};torch.save(initcp,folder/'initial.pt');loaded=TSISystem(folder/'initial.pt').language
 with torch.no_grad():loaded.cache={k:v.clone() for k,v in m.cache.items()};oo,pp,tt=loaded([r['text'] for r in checkrows]);assert torch.equal(o,oo) and torch.equal(q,pp)
 opt=torch.optim.AdamW([p for p in m.parameters() if p.requires_grad],lr=.0005,weight_decay=0);checks=[]
 for step,rows in enumerate(batches,1):
  m.zero_grad();o,p,t=m([r['text'] for r in rows]);mask=required(rows);gold=torch.tensor([r['operator'] for r in rows])
  with torch.no_grad():old_o,old_p,old_t=teacher([r['text'] for r in rows])
  op_loss=torch.nn.functional.cross_entropy(o,gold);arg_loss=semantic_pointer_loss(p,t,rows,mask);loss=op_loss+arg_loss;keep_op=old_o.argmax(-1)==gold;keep_args=torch.zeros_like(mask)
  for j,row in enumerate(rows):
   names=[row['text'][a:b+1] for a,b in [row['spans'][:2],row['spans'][2:]]]
   for slot in range(2):keep_args[j,slot]=bool(mask[j,slot]) and old_t[j][int(old_p[j,slot].argmax())][0]==names[slot]
  if keep_op.any():loss=loss+.2*torch.nn.functional.kl_div(o[keep_op].log_softmax(-1),old_o[keep_op].softmax(-1),reduction='batchmean')
  if keep_args.any():loss=loss+.2*torch.nn.functional.kl_div(p[keep_args].log_softmax(-1),old_p[keep_args].softmax(-1),reduction='batchmean')
  assert torch.isfinite(loss);loss.backward();assert all(z.grad is None or torch.isfinite(z.grad).all() for z in m.parameters());torch.nn.utils.clip_grad_norm_([p for p in m.parameters() if p.requires_grad],1.);opt.step();assert all(torch.isfinite(z).all() for z in m.parameters());assert all(torch.equal(z.detach(),fixed[n]) for n,z in m.named_parameters() if n in fixed)
  entry={'step':step,'operator_loss':float(op_loss.detach()),'argument_loss':float(arg_loss.detach()),'frozen_source_base_bitwise_unchanged':True};checks.append(entry);cp={'model_kind':'word_context_expansion','expansion_width':width,'weights':m.trainable_state(),'optimizer':opt.state_dict(),'torch_rng':torch.get_rng_state(),'python_rng':random.getstate(),'last_batch':rows,'step':step,'next_index':step,'base_path':basecp['base_path'],'base_sha':basecp['base_sha'],'source_sha':sha,'schedule_path':str(STORE/'schedule.pt'),'trainable_names':[n for n,p in m.named_parameters() if p.requires_grad],'optimizer_initialization':'freshAdamWsingleexpansion_*group.lr0005/nodecay; freezeallSOURCE beforeload','acceptance':entry};tmp=folder/f'step_{step}.tmp';torch.save(cp,tmp);os.replace(tmp,folder/f'step_{step}.pt')
  if step%10==0:print(json.dumps({'arm':arm,'native_parser_parameters':native,'new_trainable_parameters':active,'check':entry}),flush=True)
 held=evaluate(m,data['held_rows']);report['arms'][arm]={'width':width,'native_parser_parameters':native,'new_trainable_parameters':active,'combined_parameters_base_once':108725+5363+native,'initial_source_exact':True,'factory_reload_exact':True,'checks':checks,'held_DIAGNOSTIC':held};OUT.write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps({'arm':arm,'held_DIAGNOSTIC':{k:v for k,v in held.items() if not k.endswith('flags')}}),flush=True)
for step in range(1,51):assert torch.load(STORE/'small64'/f'step_{step}.pt',weights_only=True)['last_batch']==torch.load(STORE/'large128'/f'step_{step}.pt',weights_only=True)['last_batch']
assert hashlib.sha256(source.read_bytes()).hexdigest()==sha;report['all50_batches_identical']=True;OUT.write_text(json.dumps(report,indent=2),encoding='utf-8');print('Bothcapacityarms50/sourceSHA/matchedbatches verified',flush=True)
