from pathlib import Path
import json,torch
from system import TSISystem
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1)
rows=json.loads((ROOT/'artifacts/attention_scale_validation_frozen.json').read_text(encoding='utf-8'))
rows=[x for x in rows if x['group'].startswith('unseen_')]
system=TSISystem(ROOT/'artifacts/word_attention_supervision/native_CE/step_1700.pt')
prefix="Uwzględniając podane informacje, wyznacz "
footer=" i następnie zapisz końcową odpowiedź."
report={'scope':'Read-only diagnostic on exposed fixture; same names and operation, context removal only','groups':{}}
for mode in ['original','no_prefix','no_footer','body_only']:
 texts=[]
 for row in rows:
  text=row['instruction']
  if mode in ['no_prefix','body_only'] and text.startswith(prefix):text=text[len(prefix):]
  if mode in ['no_footer','body_only'] and text.endswith(footer):text=text[:-len(footer)]
  texts.append(text)
 predictions=[]
 for start in range(0,len(texts),64):predictions.extend(system.language.interpret_batch(texts[start:start+64]))
 counts={};errors=[]
 for row,pred in zip(rows,predictions):
  g=counts.setdefault(row['operator'],{'n':0,'operator':0,'arguments':0,'exact':0});g['n']+=1
  args=row['arguments'][:1] if row['operator'] in ['READ','NOT'] else row['arguments']
  o=pred['operator']==row['operator'];a=pred['arguments']==args
  g['operator']+=o;g['arguments']+=a;g['exact']+=o and a
  if not a and len(errors)<10:errors.append({'instruction':row['instruction'],'expected':args,'parsed':pred})
 report['groups'][mode]={'counts':counts,'errors':errors};print(mode,counts,flush=True)
(ROOT.parents[1]/'outputs/TSI_JEZYK_WSTEP_DOPISEK_DIAGNOZA.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
