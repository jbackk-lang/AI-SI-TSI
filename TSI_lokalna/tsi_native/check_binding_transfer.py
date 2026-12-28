"""Post-selection transfer check; never used to select the evaluated checkpoints."""
from pathlib import Path
import json,re,torch
from tokenizers import Tokenizer
from native_generator import Generator
W=Path(__file__).resolve().parent;R=W/'binding-transfer-20261023';R.mkdir(exist_ok=True)
if (R/'outputs.json').exists():raise RuntimeError('Preserve previous evaluation')
torch.set_num_threads(1)
cases=[]
for name,gen,color,hour in [('Jan','Jana','zielony',18),('Ania','Ani','czerwony',11),('Igor','Igora','żółty',9),('Ola','Oli','niebieski',19)]:
 source=f'{name} ma {color} plecak. Spotkanie rozpocznie się o {hour}.'
 cases.extend([dict(prompt=source+f' Jaki kolor ma plecak {gen}?',kind='color',expected=color),dict(prompt=source+' O której rozpocznie się spotkanie?',kind='time',expected=str(hour))])
cases.extend([
 dict(prompt='Ania ma czerwony plecak, a Jan zielony. Spotkanie jest o 18. Jakiego koloru jest plecak Jana?',kind='color',expected='zielony'),
 dict(prompt='Ania ma czerwony plecak, a Jan zielony. Spotkanie jest o 18. Jakiego koloru jest plecak Ani?',kind='color',expected='czerwony'),
 dict(prompt='Spotkanie było zaplanowane na 9, ale zmieniono godzinę na 19. Ola ma niebieski plecak. O której jest teraz spotkanie?',kind='time',expected='19'),
 dict(prompt='Spotkanie było zaplanowane na 19, ale zmieniono godzinę na 9. Ola ma niebieski plecak. O której jest teraz spotkanie?',kind='time',expected='9')])
(R/'cases.json').write_text(json.dumps(cases,ensure_ascii=False,indent=2),encoding='utf-8')
out=[]
for label,folder in [('before','fact-binding-20261023-v3'),('after','complete-values-20261023-v1')]:
 cp=torch.load(W/folder/'candidate.pt',weights_only=True,map_location='cpu');tok=Tokenizer.from_str(cp['tokenizer_json']);model=Generator(**cp['config']);model.load_state_dict(cp['weights']);model.eval()
 bos,user,assistant,eos=[tok.token_to_id(s) for s in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
 for row in cases:
  ids=[bos,user]+tok.encode(row['prompt']).ids+[assistant]
  text=tok.decode(model.generate(ids,eos,max_tokens=100))
  found=re.findall(r'\b\d+\b',text) if row['kind']=='time' else re.findall(r'\b(?:niebieski|czerwony|zielony|żółty)\b',text)
  record=dict(row,checkpoint=label,generated=text,correct=found==[row['expected']]);out.append(record)
  (R/'outputs.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(record,ensure_ascii=False),flush=True)
report=dict(scope='Post-selection transfer; engineering prompts, not a broad language benchmark',results={label:dict(correct=sum(r['correct'] for r in out if r['checkpoint']==label),total=sum(r['checkpoint']==label for r in out)) for label in ('before','after')},outputs=out,deployed=False)
(R/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
