"""Development probes: distinguish answer type and resistance to irrelevant facts."""
from pathlib import Path
import sys,json,re
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
import torch
from tokenizers import Tokenizer
from native_generator import Generator
torch.set_num_threads(1)
R=W/'native-language-semantic-20261023'
cp=torch.load(R/'candidate.pt',weights_only=True,map_location='cpu')
tok=Tokenizer.from_str(cp['tokenizer_json']); model=Generator(**cp['config']);model.load_state_dict(cp['weights']);model.eval()
bos,user,assistant,eos=[tok.token_to_id(s) for s in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
cases=[
 ('color','Ola ma niebieski plecak. Jakiego koloru jest plecak Oli?','niebieski'),
 ('color','Ola ma niebieski plecak. Spotkanie jest o 14. Jakiego koloru jest plecak Oli?','niebieski'),
 ('color','Spotkanie jest o 14. Ola ma niebieski plecak. Jakiego koloru jest plecak Oli?','niebieski'),
 ('time','Spotkanie jest o 14. O której jest spotkanie?','14'),
 ('time','Ola ma niebieski plecak. Spotkanie jest o 14. O której jest spotkanie?','14'),
 ('time','Spotkanie jest o 14. Ola ma niebieski plecak. O której jest spotkanie?','14')]
out=[]
with torch.inference_mode():
 for kind,prompt,expected in cases:
  ids=[bos,user]+tok.encode(prompt).ids+[assistant];answer=[]
  for _ in range(45):
   t=int(model(torch.tensor([ids]))[0,-1].argmax())
   if t==eos:break
   ids.append(t);answer.append(t)
  text=tok.decode(answer)
  row=dict(kind=kind,prompt=prompt,expected_value=expected,generated=text,value_present=expected in text,foreign_type=('time' if kind=='color' and re.search(r'\b(?:godzin\w*|14|17)\b',text) else 'color' if kind=='time' and 'niebies' in text else None))
  out.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
(W/'context-contamination-development-20261023.json').write_text(json.dumps(dict(checkpoint_step=cp['step'],scope='Development diagnostic, not blind evaluation',outputs=out),ensure_ascii=False,indent=2),encoding='utf-8')
