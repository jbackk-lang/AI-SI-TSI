from pathlib import Path
import json,random,hashlib,torch
from torch.nn import functional as F
from tsi import TSI
from word_language import WordInstructionBridge,tokenize
ROOT=Path(__file__).parent;STORE=ROOT/'artifacts/word_language';STORE.mkdir(exist_ok=True)
if list(STORE.glob('step_*.pt')):raise RuntimeError('Existing run: inspect before resume')
torch.set_num_threads(1);torch.manual_seed(821934);r=random.Random(192834)
base_path=ROOT/'artifacts/best/null_gate_75.pt';base=TSI(base_path);model=WordInstructionBridge(base.model);optimizer=torch.optim.AdamW([p for p in model.parameters() if p.requires_grad],lr=.002);snapshot={k:v.clone() for k,v in base.model.state_dict().items()}
pool=torch.load(ROOT/'artifacts/language_capacity_comparison/frozen_batches.pt',weights_only=True)['batches']
for path in sorted((ROOT/'artifacts/language_suffix_arity').glob('step_*.pt')):
 cp=torch.load(path,weights_only=True,map_location='cpu')
 if 'last_batch' in cp:pool.append(cp['last_batch'])
tests=json.loads((ROOT/'artifacts/language_name_coverage/monitor_frozen.json').read_text(encoding='utf-8'))
def targets(rows,tokens):
 values=[]
 for row,sentence in zip(rows,tokens):
  span=row['spans'];indices=[]
  for start,end in [(span[0],span[1]),(span[2],span[3])]:
   match=[i for i,(w,a,b) in enumerate(sentence) if a==start and b==end+1]
   if len(match)!=1:raise ValueError('Target is not an identifier token')
   indices.append(match[0])
  values.append(indices)
 return torch.tensor(values)
def evaluate():
 model.eval();groups={}
 with torch.no_grad():
  for i in range(0,len(tests),64):
   rows=tests[i:i+64];o,p,t=model([x['text'] for x in rows]);gold=targets(rows,t);ops=o.argmax(-1);args=p.argmax(-1)
   for k,row in enumerate(rows):
    arity=1 if row['operator'] in [0,6] else 2;oc=int(ops[k])==row['operator'];ac=torch.equal(args[k,:arity],gold[k,:arity]);g=groups.setdefault(row['group'],dict(n=0,operator=0,arguments=0,exact=0));g['n']+=1;g['operator']+=oc;g['arguments']+=ac;g['exact']+=oc and ac
 return groups
report=dict(state='running',trainable_parameters=sum(p.numel() for p in model.parameters() if p.requires_grad),shared_frozen_base_parameters=sum(p.numel() for p in base.model.parameters()),base_sha=base.checkpoint_sha256,checks=[],scope='Word tokenizer supplies syntax boundaries; operator and argument roles learned; frozen base supplies word vectors')
for step in range(1,301):
 rows=pool[r.randrange(len(pool))];model.train();optimizer.zero_grad();o,p,t=model([x['text'] for x in rows]);gold=torch.tensor([x['operator'] for x in rows]);args=targets(rows,t);mask=torch.ones_like(args,dtype=torch.bool);mask[(gold==0)|(gold==6),1]=False
 loss=F.cross_entropy(o,gold)+F.cross_entropy(p.reshape(-1,p.shape[-1])[mask.reshape(-1)],args.reshape(-1)[mask.reshape(-1)]);assert torch.isfinite(loss);loss.backward();assert all(parameter.grad is None or torch.isfinite(parameter.grad).all() for parameter in model.parameters());torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad],1);optimizer.step();assert all(torch.isfinite(parameter).all() for parameter in model.parameters())
 path=STORE/f'step_{step}.pt';tmp=path.with_suffix('.tmp');torch.save(dict(weights=model.trainable_state(),optimizer=optimizer.state_dict(),step=step,model_kind='word_instruction_bridge',base_sha=base.checkpoint_sha256,base_path=str(base_path),rng=r.getstate(),torch_rng=torch.get_rng_state()),tmp);tmp.replace(path)
 if step%50==0:
  entry=dict(step=step,groups=evaluate(),loss=float(loss.detach()),base_bitwise_unchanged=all(torch.equal(v,snapshot[k]) for k,v in base.model.state_dict().items()));report['checks'].append(entry);print(entry,flush=True);(ROOT.parents[1]/'outputs/TSI_JEZYK_SLOWA_NAUKA.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
report['state']='completed_requires_fresh_end_to_end_validation';(ROOT.parents[1]/'outputs/TSI_JEZYK_SLOWA_NAUKA.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
