from pathlib import Path
import sys,json,hashlib
W=Path(__file__).resolve().parent;sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
import torch
from joint_core import restore_joint
from dialogue_readout import DialogueReadout
torch.set_num_threads(2)
R=W/'dual-ablation-20261023';R.mkdir(exist_ok=True)
model=restore_joint(torch.load(W/'joint-rehearsal-protected-v1/candidate.pt',weights_only=True,map_location='cpu')).eval();tok=model._tokenizer
c=torch.load(W/'open-dialogue-2026-10-21/generalization-2026-10-22-v1/candidate.pt',weights_only=True,map_location='cpu');head=DialogueReadout(c['width'],c['vocab'],model.cores[1].base.output.weight);head.load_state_dict(c['weights']);head.eval()
bos,user,assistant,eos=[tok.token_to_id(s) for s in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
trace={0:{},1:{}}
def hook(branch,kind):
 def record(module,args):
  value=args[0] if kind=='tokens' else args[0][...,-4:]
  trace[branch][kind]=hashlib.sha256(json.dumps(value.detach().cpu().tolist()).encode()).hexdigest()
 return record
handles=[]
for branch in (0,1):
 handles.append(model.cores[branch].base.embedding.register_forward_pre_hook(hook(branch,'tokens')))
 handles.append(model.cores[branch].lexical_projection.register_forward_pre_hook(hook(branch,'roles')))
cases=[('Co znaczy programowanie?','Programowanie'),('Jak rozumiesz tworzenie programu komputerowego?','Programowanie'),('Tekst: Ola ma niebieski plecak. Pytanie: Jakiego koloru jest plecak Oli?','Plecak')]
checks=[]
with torch.inference_mode():
 for prompt,gold in cases:
  ids=[bos,user]+tok.encode(prompt).ids+[assistant];x=torch.tensor([ids]);p=torch.tensor([len(ids)]);g=torch.zeros_like(x)
  model.coupling_enabled=True;_,mixed=model.cores[1].represent(x,p,g)
  assert trace[0]['tokens']==trace[1]['tokens'] and trace[0]['roles']==trace[1]['roles']
  model.coupling_enabled=False;_,second=model.cores[1].represent(x,p,g);_,first=model.cores[0].represent(x,p,g);alpha=model.sync_logit.sigmoid()
  assert torch.allclose(mixed,(1-alpha)*second+alpha*first,atol=1e-6)
  ranks={}
  for name,h in [('first',first),('second',second),('combined',mixed)]:
   logits=head(h)[0,-1];token=tok.encode(gold).ids[0];ranks[name]={'gold_first_token_rank':int((logits>logits[token]).sum())+1,'gold_first_token_probability':float(logits.softmax(-1)[token])}
  row={'prompt':prompt,'identical_input_tokens':True,'identical_input_roles':True,'first_weight':float(alpha),'ranks':ranks};checks.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
(R/'input-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
for h in handles:h.remove()
outputs=[]
with torch.inference_mode():
 for mode in ('first','second','combined'):
  for prompt,_ in cases:
   ids=[bos,user]+tok.encode(prompt).ids+[assistant];prefix=len(ids);result=[];model.coupling_enabled=mode=='combined'
   for _ in range(min(45,model.config['context']-prefix)):
    x=torch.tensor([ids]);g=torch.zeros_like(x);p=torch.tensor([prefix]);core=model.cores[0] if mode=='first' else model.cores[1];_,h=core.represent(x,p,g);token=int(head(h)[0,-1].argmax())
    if token==eos:break
    ids.append(token);result.append(token)
   row={'mode':mode,'prompt':prompt,'generated':tok.decode(result)};outputs.append(row);(R/'outputs.json').write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(row,ensure_ascii=False),flush=True)
(R/'report.json').write_text(json.dumps({'input_checks':checks,'outputs':outputs,'shared_readout_fixed':True,'limitation':'Inference ablation of a readout trained on the combined representation; no automatic model replacement'},ensure_ascii=False,indent=2),encoding='utf-8')
