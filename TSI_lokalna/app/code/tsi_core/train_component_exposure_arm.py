from pathlib import Path
import json,random,hashlib,torch
from torch.nn import functional as F
from tsi import TSI
from word_language import WordInstructionBridge,tokenize
from word_attention import WordAttentionBridge
ROOT=Path(__file__).parent;STORE=ROOT/'artifacts/component_exposure_comparison'/__import__('sys').argv[1];STORE.mkdir(parents=True,exist_ok=True)
if list(STORE.glob('step_*.pt')):raise RuntimeError('Existing run: inspect before resume')
torch.set_num_threads(1);torch.manual_seed(821934);r=random.Random(192834)
base_path=ROOT/'artifacts/best/null_gate_75.pt';base=TSI(base_path);model=WordAttentionBridge(base.model);optimizer=torch.optim.AdamW([p for p in model.parameters() if p.requires_grad],lr=.002);snapshot={k:v.clone() for k,v in base.model.state_dict().items()}
pool=torch.load(ROOT/'artifacts/word_language_stabilization/frozen_pool.pt',weights_only=True)['batches']
torch.save(dict(batches=pool),STORE/'frozen_pool.pt')
source=torch.load(ROOT/'artifacts/best/word_operator_control_50.pt',weights_only=True,map_location='cpu')
assert source['base_sha']==base.checkpoint_sha256
from word_lexical_attention import WordLexicalAttention
model=WordLexicalAttention(base.model);model.load_trainable_state(source['weights'])
for parameter in model.context.parameters():parameter.requires_grad_(False)
optimizer=torch.optim.AdamW(list(model.operator.parameters())+list(model.arguments.parameters()),lr=.0002);optimizer.add_param_group(dict(params=list(model.attention_score.parameters())+list(model.attention_delta.parameters()),lr=.0002));
context_snapshot={k:v.clone() for k,v in model.context.state_dict().items()}
for group in optimizer.param_groups:group['lr']=.0002
optimizer.add_param_group(dict(params=[p for n,p in model.named_parameters() if n.startswith('lexical_')],lr=.0002))
# Fresh optimizers BOTH: source was operator-only, trainable parameter list now differs.
r.setstate(source['rng']);torch.set_rng_state(source['torch_rng'])
teacher=WordLexicalAttention(base.model);teacher.load_trainable_state(source['weights']);teacher.eval()
for parameter in teacher.parameters():parameter.requires_grad_(False)
training_names=set()
for batch in pool:
 for row in batch:
  training_names.update(row['text'][row['spans'][j]:row['spans'][j+1]+1] for j in [0,2])
(STORE/'training_names_seen.json').write_text(json.dumps(sorted(training_names),ensure_ascii=False),encoding='utf-8')


from language import LANGUAGE_OPERATORS


from collections import Counter
dataset=torch.load(ROOT/'artifacts/context_components_clean_training/rows.pt',weights_only=True)['rows'];by_pair={}
for row in dataset:by_pair.setdefault(row['pair_id'],{})[row['group']]=row
held=['both_0_0','both_1_1','both_2_2'];cells=[(i,j) for i in range(3) for j in range(3) if i!=j];keys=sorted(by_pair)
torch.save({'rows':dataset,'held_groups':held,'scope':'HeldWHOLEcombinationTRAIN, allcomponentwords/namepairs may be known'},STORE/'split.pt')
replay=torch.load(ROOT/'artifacts/composition_retention_mining/rows.pt',weights_only=True)['rows']+torch.load(ROOT/'artifacts/footer_contrast_training/rows.pt',weights_only=True)['rows']
replay+=[x for x in torch.load(ROOT/'artifacts/parser_quality/rows.pt',weights_only=True)['rows'] if x.get('group')=='quality_train_valid_same_args']
training_names.update(x['text'][x['spans'][h]:x['spans'][h+1]+1] for x in dataset+replay for h in [0,2])
scheduler=random.Random(913827654);replay_rng=random.Random(318927);schedule=[];paired_schedule=[]
for k in range(50):
 batch=[replay[replay_rng.randrange(len(replay))] for j in range(34)];meta=[]
 for pair in range(18):
  key=keys[scheduler.randrange(len(keys))];i,j=cells[scheduler.randrange(len(cells))];items=by_pair[key]
  separate=[items['prefix_'+str(i)],items['footer_'+str(j)]];joint=[items['both_'+str(i)+'_'+str(j)],items['plain']]
  assert Counter(w for row in separate for w,a,b in tokenize(row['text']))==Counter(w for row in joint for w,a,b in tokenize(row['text']))
  assert Counter(row['operator'] for row in separate)==Counter(row['operator'] for row in joint)
  batch.extend(joint if __import__('sys').argv[1]=='joint_context' else separate);meta.append([key,i,j])
 schedule.append(batch);paired_schedule.append(meta)
torch.save({'batches':schedule,'paired_schedule':paired_schedule,'scope':'Same50x70:34COMMONreplay+36two-rowpairs;equalwords/operators/body/nameoccurrences, only cooccurrence differs'},STORE/'schedule.pt')
def balanced_rows():return schedule[step-1]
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
torch.set_rng_state(source['torch_rng'])
for step in range(1,51):
 rows=balanced_rows();model.train();optimizer.zero_grad();o,p,t=model([x['text'] for x in rows]);gold=torch.tensor([x['operator'] for x in rows]);args=targets(rows,t);mask=torch.ones_like(args,dtype=torch.bool);mask[(gold==0)|(gold==6),1]=False
 loss=F.cross_entropy(o,gold)+F.cross_entropy(p.reshape(-1,p.shape[-1])[mask.reshape(-1)],args.reshape(-1)[mask.reshape(-1)])
 with torch.no_grad():to,tp,tt=teacher([x['text'] for x in rows]);correct_op=to.argmax(-1)==gold;correct_args=((tp.argmax(-1)==args)|~mask).all(-1)
 if correct_op.any():loss+=.2*F.kl_div(F.log_softmax(o[correct_op],-1),F.softmax(to[correct_op],-1),reduction='batchmean')
 selected=(mask&correct_args.unsqueeze(-1)).reshape(-1)
 if selected.any():loss+=.2*F.kl_div(F.log_softmax(p.reshape(-1,p.shape[-1])[selected],-1),F.softmax(tp.reshape(-1,tp.shape[-1])[selected],-1),reduction='batchmean')
 if False:
  from word_language import WordInstructionBridge
  names=[item['text'][item['spans'][h]:item['spans'][h+1]+1] for item in rows for h in [0,2]]
  residual=model.vectors(names)-WordInstructionBridge.vectors(model,names)
  loss+=residual.square().sum(-1).mean()
 assert torch.isfinite(loss);loss.backward();assert all(parameter.grad is None or torch.isfinite(parameter.grad).all() for parameter in model.parameters());torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad],1);optimizer.step();assert all(torch.isfinite(parameter).all() for parameter in model.parameters())
 assert all(torch.equal(v,snapshot[k]) for k,v in base.model.state_dict().items())
 assert all(torch.equal(v,context_snapshot[k]) for k,v in model.context.state_dict().items())
 path=STORE/f'step_{step}.pt';tmp=path.with_suffix('.tmp');torch.save(dict(weights=model.trainable_state(),optimizer=optimizer.state_dict(),step=step,model_kind='word_lexical_attention',base_sha=base.checkpoint_sha256,base_path=str(base_path),rng=r.getstate(),torch_rng=torch.get_rng_state(),source='best/word_operator_control_50.pt',source_sha=hashlib.sha256((ROOT/'artifacts/best/word_operator_control_50.pt').read_bytes()).hexdigest(),branch_supervision=False,trainable_parameters=sum(p.numel() for p in model.parameters() if p.requires_grad),optimizer_initialization='fresh_BOTH_trainable_list_changed_source_optimizer_archived',context_frozen=True,last_batch=rows,pool_file=str(STORE/'frozen_pool.pt'),schedule_file=str(STORE/'schedule.pt'),next_batch_index=step),tmp);tmp.replace(path)
 if step%50==0:
  entry=dict(step=step,groups=evaluate(),loss=float(loss.detach()),base_bitwise_unchanged=all(torch.equal(v,snapshot[k]) for k,v in base.model.state_dict().items()),context_bitwise_unchanged=all(torch.equal(v,context_snapshot[k]) for k,v in model.context.state_dict().items()));report['checks'].append(entry);print(entry,flush=True);(ROOT.parents[1]/('outputs/TSI_KOMPONENTY_EKSPOZYCJA_NAUKA_'+__import__('sys').argv[1]+'.json')).write_text(json.dumps(report,indent=2),encoding='utf-8')
(STORE/'training_names_seen.json').write_text(json.dumps(sorted(training_names)),encoding='utf-8');report['state']='completed_requires_fresh_end_to_end_validation';(ROOT.parents[1]/('outputs/TSI_KOMPONENTY_EKSPOZYCJA_NAUKA_'+__import__('sys').argv[1]+'.json')).write_text(json.dumps(report,indent=2),encoding='utf-8')
