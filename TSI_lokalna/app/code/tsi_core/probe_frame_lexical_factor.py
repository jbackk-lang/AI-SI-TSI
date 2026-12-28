from pathlib import Path
import json,torch
from system import TSISystem
ROOT=Path(__file__).parent;torch.set_num_threads(1)
fixture=json.loads((ROOT/'artifacts/body_attention_validation_frozen.json').read_text(encoding='utf-8'))
system=TSISystem(ROOT/'artifacts/word_attention_supervision/native_CE/step_1700.pt')
bodies={'READ':'wartość {a}','NOT':'negację {a}','AND':'{a} oraz {b}','OR':'{a} lub {b}','XOR':'{a} albo {b}','IMPLIES':'jeśli {a}, to {b}','EQUIV':'równoważność {a} i {b}'}
rows=[];seen=set()
for row in fixture:
 if not row['group'].startswith('known_form'):continue
 key=(row['operator'],tuple(row['arguments']))
 if key in seen:continue
 seen.add(key);op=row['operator'];a=row['arguments'][0];b=row['arguments'][-1];body=bodies[op].format(a=a,b=b)
 for mode,text in [('reference',row['instruction']),('known_words_recombined','Na podstawie pamięci, oblicz '+body+' i wypisz odpowiedź.'),('novel_intro','Przyjmując te informacje, oblicz '+body+' i wypisz odpowiedź.'),('novel_footer','Na podstawie pamięci, oblicz '+body+' po czym zapisz uzyskany wynik.')]:
  rows.append({'mode':mode,'text':text,'op':op,'args':[a] if op in ['READ','NOT'] else [a,b]})
counts={}
for start in range(0,len(rows),64):
 batch=rows[start:start+64];pred=system.language.interpret_batch([x['text'] for x in batch])
 for x,p in zip(batch,pred):
  g=counts.setdefault(x['mode'],{'n':0,'operator':0,'arguments':0,'exact':0});g['n']+=1;o=x['op']==p['operator'];a=x['args']==p['arguments'];g['operator']+=o;g['arguments']+=a;g['exact']+=o and a
report={'scope':'Read-only matched exposed names. Known words means observed in inspected pool/recent batches, not exhaustive lineage. Changed phrase is also changed syntax; this isolates location of lexical changes, not pure semantic causality. No training.', 'groups':counts}
(ROOT.parents[1]/'outputs/TSI_RAMY_SLOWNICTWO_ROZDZIELENIE.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(counts,flush=True)
