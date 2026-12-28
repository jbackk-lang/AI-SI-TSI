from pathlib import Path
import torch,json
from system import TSISystem
from word_relational_residual import WordRelationalResidual
from semantic_pointer_training import semantic_pointer_correct
ROOT=Path(__file__).parent;torch.set_num_threads(1);OUT=ROOT.parents[1]/'outputs/TSI_RELACJE_TWARDY_WARUNEK_TRENING.json'
if OUT.exists():raise RuntimeError('Existing TRAIN selection exists')
schedule=torch.load(ROOT/'artifacts/relational_comparison/schedule.pt',weights_only=True);unique={}
for batch in schedule['batches']:
 for r in batch:unique.setdefault(r['text'],r)
rows=list(unique.values());teacher=TSISystem(ROOT/'artifacts/best/word_operator_control_50.pt').language
# Cache frozen input features and source NN logits; never cache labels or answers for inference.
batches=[]
with torch.no_grad():
 for start in range(0,len(rows),64):
  rr=rows[start:start+64];texts=[r['text'] for r in rr];o,p,t=teacher(texts);words=[word[0] for sentence in t for word in sentence];flat=teacher.vectors(words);x=torch.zeros(len(rr),p.shape[-1],96);offset=0
  for j,tokens in enumerate(t):x[j,:len(tokens)]=flat[offset:offset+len(tokens)];offset+=len(tokens)
  valid=torch.arange(x.shape[1])[None,:]<torch.tensor([len(sentence) for sentence in t])[:,None];required=torch.tensor([[True,r['operator'] not in [0,6]] for r in rr]);gold=torch.tensor([r['operator'] for r in rr]);sourcecorrect=(o.argmax(-1)==gold)&semantic_pointer_correct(p,t,rr,required);batches.append(dict(rows=rr,tokens=t,features=x,valid=valid,operator=o,pointer=p,required=required,gold=gold,sourcecorrect=sourcecorrect))
def evaluate_cached(model,b):
 x=b['features'];valid=b['valid'];z=model.relation_project(x)
 if model.relational_enabled:
  q,k,v=model.relation_qkv(z).chunk(3,-1);pos=torch.arange(x.shape[1]);distance=(pos[None,:]-pos[:,None]).clamp(-16,16)+16;score=(q@k.transpose(-1,-2))/(32**.5)+model.relation_relative[distance][None,:,:];att=score.masked_fill(~valid[:,None,:],-1e4).softmax(-1);z=model.relation_norm1(z+model.relation_output(att@v))
 else:z=model.relation_norm1(z)
 z=model.relation_norm2(z+model.relation_ff(z));pool=model.relation_pool(z).squeeze(-1).masked_fill(~valid,-1e4).softmax(-1);o=b['operator']+model.relation_operator((pool[:,:,None]*z).sum(1));p=b['pointer']+model.relation_arguments(z).transpose(1,2).masked_fill(b['pointer']<=-1e3,0);return (o.argmax(-1)==b['gold'])&semantic_pointer_correct(p,b['tokens'],b['rows'],b['required'])
checks=[];models={arm:WordRelationalResidual(teacher.memory) for arm in ['token_local','relational']}
with torch.no_grad():
 for arm,model in models.items():
  for step in range(1,51):
   path=ROOT/'artifacts/relational_comparison'/arm/f'step_{step}.pt';cp=torch.load(path,weights_only=True);model.load_trainable_state(cp['weights']);model.relational_enabled=cp['relational_enabled'];lost=gained=correct=0
   for b in batches:
    flags=evaluate_cached(model,b);lost+=int((b['sourcecorrect']&~flags).sum());gained+=int((~b['sourcecorrect']&flags).sum());correct+=int(flags.sum())
   checks.append(dict(arm=arm,step=step,path=str(path),protected_lost=lost,gained=gained,correct=correct,eligible=lost==0))
   if step%10==0:print(json.dumps(checks[-1]),flush=True)
eligible=[c for c in checks if c['eligible'] and c['gained']>0];selected=max(eligible,key=lambda c:(c['gained'],-c['step'])) if eligible else None
OUT.write_text(json.dumps(dict(scope='READONLY TRAIN-only checkpoint assessment, fixed hard condition ZERO lost sourcecorrect opANDrequiredargs on ALLactualconsumed1617uniqueTRAINrows. No weights/threshold edits/testselection. FrozenNNfeatures cached for diagnosis only. Selected state is next-validation candidate NOT deployment; constraint only TRAIN cannot guarantee unseen retention.',n=len(rows),source_correct=sum(int(b['sourcecorrect'].sum()) for b in batches),checks=checks,selected_for_next_validation=selected,zero_loss_positive_gain_states=len(eligible)),indent=2),encoding='utf-8');print(json.dumps(dict(selected=selected,eligible_positive_gain=len(eligible))),flush=True)
