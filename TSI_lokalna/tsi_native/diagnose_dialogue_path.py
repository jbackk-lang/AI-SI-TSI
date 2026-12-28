from pathlib import Path
import sys
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
import torch,json,time
from joint_core import restore_joint
from dialogue_readout import DialogueReadout,hidden,answer
W=Path(__file__).resolve().parent;R=W/'dialogue-path-diagnostic-20261023';R.mkdir(exist_ok=True)
torch.set_num_threads(2)
cp=torch.load(W/'joint-rehearsal-protected-v1/candidate.pt',weights_only=True,map_location='cpu');model=restore_joint(cp).eval();tok=model._tokenizer
hp=W/'open-dialogue-2026-10-21/generalization-2026-10-22-v1/candidate.pt';c=torch.load(hp,weights_only=True,map_location='cpu');head=DialogueReadout(c['width'],c['vocab'],model.cores[1].base.output.weight);head.load_state_dict(c['weights']);head.eval()
bos,user,assistant,eos=[tok.token_to_id(s) for s in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
rows=[];features=[]
for prompt in ['Co znaczy programowanie?','Czym jest programowanie?','Jak rozumiesz tworzenie programu komputerowego?']:
 ids=[bos,user]+tok.encode(prompt).ids+[assistant];x=torch.tensor([ids]);g=torch.zeros_like(x)
 with torch.inference_mode():
  _,h=model.cores[1].represent(x,torch.tensor([len(ids)]),g);logits=head(h)[0,-1];top=logits.topk(5)
  gold=tok.encode('Programowanie').ids[0];rank=int((logits>logits[gold]).sum())+1;features.append(h[0,-1].clone())
 row={'prompt':prompt,'gold_first_token_rank':rank,'top_tokens':[tok.decode([int(v)]) for v in top.indices],'gold_first_token_probability':float(logits.softmax(-1)[gold])};rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
cos=torch.nn.functional.cosine_similarity(features[0][None],torch.stack(features),dim=-1).tolist()
(R/'prefix_diagnostic.json').write_text(json.dumps({'rows':rows,'last_state_cosine_to_known':cos},ensure_ascii=False,indent=2),encoding='utf-8')
source='Temperatura – jedna z podstawowych wielkości fizycznych (parametrów stanu) w termodynamice.'
prompt='[S1] Temperatura: '+source+'\nPytanie: Co to jest Temperatura?'
count=[0]
def hook(*args):count[0]+=1
handle=model.cores[1].query.register_forward_hook(hook)
start=time.monotonic();raw=model.answer(prompt,max_new_tokens=70);old_count=count[0];count[0]=0
new=answer(model,head,prompt,70);new_count=count[0];handle.remove()
report={'source':source,'prompt':prompt,'joint_core_answer':raw,'dialogue_head_answer':new,'learned_pointer_calls_joint':old_count,'learned_pointer_calls_dialogue':new_count,'seconds':time.monotonic()-start}
(R/'source_path.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False),flush=True)
