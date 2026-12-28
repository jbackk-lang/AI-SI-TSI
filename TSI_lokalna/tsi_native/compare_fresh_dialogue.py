"""Isolated equal-budget comparison; never replaces accepted production weights."""
from pathlib import Path
import sys,json,time,ast,random,hashlib
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
import torch
from torch.nn import functional as F
from joint_core import restore_joint
from dialogue_readout import DialogueReadout,hidden,answer
torch.set_num_threads(2)
R=W/'fresh-vs-continued-20261023';R.mkdir(exist_ok=True)
if (R/'protocol.json').exists():raise RuntimeError('Preserve existing run')
O=W/'open-dialogue-2026-10-21'
cp=torch.load(W/'joint-rehearsal-protected-v1/candidate.pt',weights_only=True,map_location='cpu');model=restore_joint(cp).eval()
for v in model.parameters():v.requires_grad_(False)
tok=model._tokenizer
bos,user,assistant,eos=[tok.token_to_id(s) for s in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
c=torch.load(O/'generalization-2026-10-22-v1/candidate.pt',weights_only=True,map_location='cpu')
d=json.loads((O/'curated.json').read_text(encoding='utf-8'))
extra=json.loads((W/'dialogue-generalization-data-20261022.json').read_text(encoding='utf-8'))
train=d['train']+extra['train']
tree=ast.parse((W/'train_dialogue_readout.py').read_text(encoding='utf-8'));exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('cache','loss')],type_ignores=[]),'helpers','exec'))
protocol={'arms':['continued','fresh_readout'],'fixed_dual_core':True,'fresh_scope':'New dialogue blocks and readout initialized from own core output embedding; no external weights','same_data_and_batch_sequence':True,'training_rows':len(train),'max_steps_per_arm':400,'max_training_seconds_per_arm':180,'learning_rate':0.0003,'automatic_deployment':False,'old_accepted_weights_preserved':True,'protection':'Fresh experimental arm cannot be promoted unless previous skills survive final validation'}
(R/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8');print(json.dumps(protocol),flush=True)
cached=cache(train)
rng=random.Random(20261023);batches=[rng.choices(range(len(cached)),k=6) for _ in range(400)]
probes=[r for r in d['train'] if r.get('kind')=='authored_dialogue'][:4]+extra['held_out']
summary={}
for arm in ('continued','fresh_readout'):
 torch.manual_seed(20261023);readout=DialogueReadout(c['width'],c['vocab'],model.cores[1].base.output.weight)
 if arm=='continued':readout.load_state_dict(c['weights'])
 optimizer=torch.optim.AdamW(readout.parameters(),lr=.0003,weight_decay=.01);start=time.monotonic();history=[]
 for step,indices in enumerate(batches,1):
  readout.train();v=loss([cached[i] for i in indices]);optimizer.zero_grad(set_to_none=True);v.backward();torch.nn.utils.clip_grad_norm_(readout.parameters(),1,error_if_nonfinite=True);optimizer.step()
  if step%25==0:
   record={'arm':arm,'step':step,'nll':float(v.detach()),'seconds':round(time.monotonic()-start,1)};history.append(record);print(json.dumps(record),flush=True)
  if time.monotonic()-start>=180:break
 torch.save({**c,'weights':readout.state_dict(),'experiment':arm},R/(arm+'.pt'))
 outputs=[];readout.eval()
 for row in probes:
  text=answer(model,readout,row['prompt'],min(90,len(tok.encode(row['answer']).ids)+10));outputs.append(dict(row,generated=text,exact=text==row['answer']))
  (R/(arm+'-outputs.json')).write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf-8')
 summary[arm]={'steps':step,'training_seconds':time.monotonic()-start,'history':history,'exact_probe_answers':sum(r['exact'] for r in outputs),'probes':len(outputs),'outputs':outputs}
 (R/'report.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({'arm':arm,'exact_probe_answers':summary[arm]['exact_probe_answers'],'probes':len(outputs)}),flush=True)
