from pathlib import Path
import json,torch,collections
from system import TSISystem
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1)
rows=json.loads((ROOT/'artifacts/word_context_invariance_validation_frozen.json').read_text(encoding='utf-8'))
rows=[r for r in rows if r['group'].startswith('new_context')]
system=TSISystem(ROOT/'artifacts/word_attention_supervision/native_CE/step_1700.pt')
bodies={'READ':'wartość {a}','NOT':'negację {a}','AND':'{a} oraz {b}','OR':'{a} lub {b}','XOR':'{a} albo {b}','IMPLIES':'jeśli {a}, to {b}','EQUIV':'równoważność {a} i {b}'}
counts={};examples=[]
with torch.no_grad():
 for start in range(0,len(rows),64):
  batch=rows[start:start+64];o,p,t=system.language([r['instruction'] for r in batch]);attention=system.language.context_states['attention']
  for j,r in enumerate(batch):
   body=bodies[r['operator']].format(a=r['arguments'][0],b=r['arguments'][-1]);begin=r['instruction'].index(body);end=begin+len(body)
   indices=[i for i,(_,a,b) in enumerate(t[j]) if a>=begin and b<=end];mass=float(attention[j,indices].sum())
   predicted=LANGUAGE_OPERATORS[int(o[j].argmax())];key='correct_operator' if predicted==r['operator'] else 'wrong_operator'
   g=counts.setdefault(key,{'n':0,'body_attention_mass_sum':0.,'body_token_fraction_sum':0.,'top_attention_inside_body':0});g['n']+=1;g['body_attention_mass_sum']+=mass;g['body_token_fraction_sum']+=len(indices)/len(t[j]);g['top_attention_inside_body']+=int(attention[j].argmax()) in indices
   if key=='wrong_operator' and len(examples)<20:
    top=attention[j,:len(t[j])].topk(3).indices.tolist();examples.append({'text':r['instruction'],'gold':r['operator'],'predicted':predicted,'body_mass':mass,'highest_attention_words':[t[j][i][0] for i in top]})
report={'scope':'Read-only exposed diagnostic; expected body boundary computed ONLY for test measurement, not inference rule','counts':counts,'examples':examples}
(ROOT.parents[1]/'outputs/TSI_OPERATOR_KONTEKST_UWAGA_DIAGNOZA.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(counts,flush=True)
