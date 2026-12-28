from pathlib import Path
import sys,json
W=Path(__file__).resolve().parent;sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
import torch
from tokenizers import Tokenizer
from native_generator import Generator
torch.set_num_threads(2);R=W/'native-language-foundation-20261023';cp=torch.load(R/'candidate.pt',weights_only=True,map_location='cpu');tok=Tokenizer.from_str(cp['tokenizer_json']);model=Generator(**cp['config']);model.load_state_dict(cp['weights']);model.eval()
bos,user,assistant,eos=[tok.token_to_id(s) for s in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
rows=json.loads((W/'dialogue-generalization-data-20261022.json').read_text(encoding='utf-8'))['held_out']+json.loads((R/'frames-dev.json').read_text(encoding='utf-8'))[:3]
outputs=[]
with torch.inference_mode():
 for row in rows:
  ids=[bos,user]+tok.encode(row['prompt']).ids+[assistant];result=[]
  for _ in range(min(90,cp['config']['context']-len(ids))):
   token=int(model(torch.tensor([ids]))[0,-1].argmax())
   if token==eos:break
   result.append(token);ids.append(token)
  text=tok.decode(result);outputs.append(dict(row,generated=text));print(json.dumps({'prompt':row['prompt'],'generated':text},ensure_ascii=False),flush=True)
(R/('development-preview-step-'+str(cp['step'])+'.json')).write_text(json.dumps({'step':cp['step'],'scope':'Engineering/development preview; not final blind test','outputs':outputs},ensure_ascii=False,indent=2),encoding='utf-8')
