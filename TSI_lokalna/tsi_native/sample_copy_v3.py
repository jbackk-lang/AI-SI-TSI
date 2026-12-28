from pathlib import Path
import sys,json,torch
from tokenizers import Tokenizer
W=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/training/native-source-dialogue-2026-10-20/source-copy-v3')));RUN=W.parent;sys.path.insert(0,str(W));from native_generator import Generator
from copy_head_shift import CopyHead
torch.set_num_threads(1);cp=torch.load(RUN/'artifacts/candidate.pt',weights_only=True,map_location='cpu');base=Generator(**cp['config']);base.load_state_dict(cp['weights']);base.eval();hp=torch.load(W/'copy-artifacts/head.pt',weights_only=True,map_location='cpu');head=CopyHead(hp['width']);head.load_state_dict(hp['weights']);head.eval();tok=Tokenizer.from_file(str(W/'tokenizer.json'));bos,user,assistant,eos=[tok.token_to_id(x) for x in ['[BOS]','[USER]','[ASSISTANT]','[EOS]']];rows=json.loads((W/'curriculum.json').read_text(encoding='utf-8'))['dev'];results=[]
with torch.inference_mode():
 for kind in ['dialogue_grounded','source_definition']:
  row=next(r for r in rows if r.get('kind')==kind);prefix=[bos,user]+tok.encode(row['prompt']).ids+[assistant];ids=prefix[:];generated=[];cap={};hook=base.norm.register_forward_hook(lambda m,a,h:cap.update(h=h))
  for _ in range(40):
   x=torch.tensor([ids]);logits=base(x);p=head(cap['h'],x,torch.tensor([len(prefix)]),logits);index=int(p[0,-1].argmax())
   if index==eos:break
   generated.append(index);ids.append(index)
  hook.remove();results.append({'prompt':row['prompt'],'generated':tok.decode(generated),'expected':row['answer']})
print(json.dumps({'step':hp['step'],'outputs':results},ensure_ascii=False));Path('work/tsi-native-source/copy-v3-live-samples.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')

