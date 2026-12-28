from pathlib import Path
import json,torch,collections
from system import TSISystem
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1)
rows=json.loads((ROOT/'artifacts/word_context_invariance_validation_frozen.json').read_text(encoding='utf-8'))
rows=[x for x in rows if x['group'].startswith(('new_context_2','new_context_3'))]
report={'scope':'Read-only exposed test diagnosis, gold used only to measure rank; not inference correction','arms':{}}
for path in [ROOT/'artifacts/word_attention_supervision/native_CE/step_1700.pt',ROOT/'artifacts/word_context_invariance/step_1800.pt']:
 system=TSISystem(path);counts=collections.Counter();confusions=collections.Counter();errors=[]
 with torch.no_grad():
  for start in range(0,len(rows),64):
   batch=rows[start:start+64];o,p,tokens=system.language([x['instruction'] for x in batch])
   for j,row in enumerate(batch):
    confusions[(row['operator'],LANGUAGE_OPERATORS[int(o[j].argmax())])]+=1
    arity=1 if row['operator'] in ['READ','NOT'] else 2
    for head in range(arity):
     name=row['arguments'][head];indices=[i for i,x in enumerate(tokens[j]) if x[0]==name]
     if len(indices)!=1:raise ValueError('Ambiguous expected token')
     index=indices[0];rank=1+int((p[j,head]>p[j,head,index]).sum());counts['required_arguments']+=1;counts['rank1']+=rank==1;counts['rank_le3']+=rank<=3;counts['rank_le5']+=rank<=5
     if rank>1 and len(errors)<20:
      top=p[j,head].topk(min(5,len(tokens[j]))).indices.tolist()
      errors.append({'text':row['instruction'],'expected':name,'rank':rank,'top_words':[tokens[j][i][0] for i in top]})
 report['arms'][str(path)]={'ranks':dict(counts),'operator_confusion':{str(k):v for k,v in confusions.items()},'examples':errors};print(str(path),dict(counts),flush=True)
(ROOT.parents[1]/'outputs/TSI_ARGUMENTY_RANKING_DIAGNOZA.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
