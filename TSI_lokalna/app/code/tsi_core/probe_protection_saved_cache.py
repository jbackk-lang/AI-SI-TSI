from pathlib import Path
import torch,json
from system import TSISystem
from word_relational_residual import WordRelationalResidual
ROOT=Path(__file__).parent;torch.set_num_threads(1);OUT=ROOT.parents[1]/'outputs/TSI_OCHRONA_ZAPIS_CACHE_DIAGNOZA.json'
if OUT.exists():raise RuntimeError('Completed diagnosis')
cache=torch.load(ROOT/'artifacts/expanded_protection_cache/cache.pt',weights_only=True);audit=json.loads((ROOT.parents[1]/'outputs/TSI_OCHRONA_ROZSZERZONA_TRAIN_NATIVE.json').read_text());ids=[i for i in cache['protected_ids'] if not audit['arms']['expanded_protection']['flags'][i]];assert len(ids)==1;index=ids[0];e=cache['examples'][index];row=e['row'];cp=torch.load(ROOT/'artifacts/expanded_protection_heads/expanded_protection/step_50.pt',weights_only=True);source=ROOT/'artifacts/best/word_operator_control_50.pt';core=TSISystem(source);report={'scope':'Read-only TRAIN failedcase/cold-warm cache/float32 serialization diagnosis; no parameter training','training_index':index,'row':row,'variants':{}}
v=cp['head_vector'];report['stored_head_max_difference']=max(float((cp['weights']['relation_operator.weight']-v[:224].reshape(7,32).float()).abs().max()),float((cp['weights']['relation_operator.bias']-v[224:231].float()).abs().max()),float((cp['weights']['relation_arguments.weight']-v[231:].reshape(2,32).float()).abs().max()))
def summary(m):
 with torch.no_grad():o,p,t=m([row['text']])
 gold=row['operator'];wrong=o[0].clone();wrong[gold]=-1e4;result={'operator':int(o[0].argmax()),'operator_margin':float(o[0,gold]-wrong.max()),'arg_names':[t[0][int(p[0,k].argmax())][0] for k in range(len(e['names']))],'arg_margins':[]}
 for slot,name in enumerate(e['names']):
  good=torch.tensor([w[0]==name for w in t[0]]);result['arg_margins'].append(float(p[0,slot,good].max()-p[0,slot,~good].max()))
 result['correct']=result['operator']==gold and result['arg_names']==e['names'];return result
for variant in ['cold_eval','cold_trainmode','warm_protected','warm_step1_then_reload','all_words_singletons']:
 m=WordRelationalResidual(core.language.memory);m.load_trainable_state(cp['weights']);m.relational_enabled=True;m.train(variant=='cold_trainmode')
 if variant=='warm_step1_then_reload':m.load_trainable_state(torch.load(ROOT/'artifacts/expanded_protection_heads/expanded_protection/step_1.pt',weights_only=True)['weights'])
 if variant in ['warm_protected','warm_step1_then_reload']:
  with torch.no_grad():
   for start in range(0,len(cache['protected_ids']),64):m([cache['examples'][i]['row']['text'] for i in cache['protected_ids'][start:start+64]])
  if variant=='warm_step1_then_reload':m.load_trainable_state(cp['weights'])
 if variant=='all_words_singletons':
  for word in dict.fromkeys(w[0] for x in cache['examples'] for w in x['tokens']):m.vectors([word])
 report['variants'][variant]=summary(m);print(json.dumps({variant:report['variants'][variant]}),flush=True)
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print('stored head difference',report['stored_head_max_difference'],flush=True)
