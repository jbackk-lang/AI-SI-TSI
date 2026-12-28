from pathlib import Path
import torch,json
from language_selector import LanguageSelector
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1);OUT=ROOT.parents[1]/'outputs/TSI_DOPISEK_KIERUNKI_MARGINES_TRENING.json'
if OUT.exists():raise RuntimeError('Completed report exists')
m=LanguageSelector.from_checkpoint(ROOT/'artifacts/projected_selector_retention_repair/augmented/calibrated.pt')
initial=[{k:v.clone() for k,v in s.language.state_dict().items()} for s in m.systems]
c=torch.load(ROOT/'artifacts/projected_selector_retention_repair/schedule_cache.pt',weights_only=True);trainids=c['training_masks']['augmented'].nonzero().flatten().tolist();ids=(c['training_masks']['augmented']&(c['correct'][:,0]^c['correct'][:,1])).nonzero().flatten().tolist()
def args(r):return [r['text'][a:b+1] for a,b in [r['spans'][:2],r['spans'][2:]]][:1 if r['operator'] in [0,6] else 2]
same=[i for i in trainids if c['rows'][i]['operator'] not in [0,6] and len(set(args(c['rows'][i])))==1][:70]
records=[]
for cohort,indices in [('exclusive',ids),('valid_same_argument',same)]:
 for offset,i in enumerate(indices):
  r=c['rows'][i];expected=args(r);other=c['rows'][trainids[(offset+101)%len(trainids)]];extra=args(other)[0]
  if extra in expected:continue
  variants={'original':r['text'],'neutral_footer':r['text']+' Dopisek: '+('x'*len(extra))+'.','unused_name_footer':r['text']+' Dopisek: '+extra+'.'}
  if max(map(len,variants.values()))>160:continue
  data={}
  for mode,text in variants.items():
   _,outs=m.features([text]);experts=[]
   for j,(o,p,t) in enumerate(outs):
    op=LANGUAGE_OPERATORS[int(o[0].argmax())];n=1 if op in ['READ','NOT'] else 2;chosen=[t[0][int(k)][0] for k in p[0].argmax(-1)[:n]]
    # Gold-required heads measured separately from decoded arity.
    required=[t[0][int(k)][0] for k in p[0].argmax(-1)[:len(expected)]]
    seq=m.systems[j].language.context_states['sequence'][0,:len(t[0])].detach().clone()
    gold=r['operator'];wrong=o[0].clone();wrong[gold]=-1e4;opmargin=float(o[0,gold]-wrong.max())
    argmargins=[]
    for slot,name in enumerate(expected):
     good=torch.tensor([token[0]==name for token in t[0]],dtype=torch.bool);scores=p[0,slot];argmargins.append(float(scores[good].max()-scores[~good].max()))
    native=m.systems[j].language.context_states['native_operator'][0];nw=native.clone();nw[gold]=-1e4
    native_margin=float(native[gold]-nw.max())
    experts.append(dict(operator_correct=op==LANGUAGE_OPERATORS[r['operator']],required_args_correct=required==expected,parse_correct=op==LANGUAGE_OPERATORS[r['operator']] and chosen==expected,selects_unused_name=extra in chosen,operator=op,arguments=chosen,sequence=seq,operator_margin=opmargin,native_operator_margin=native_margin,required_argument_margins=argmargins))
   data[mode]=experts
  for j in range(2):
   original=data['original'][j]['sequence']
   for mode in variants:
    v=data[mode][j];seq=v.pop('sequence');v['original_token_context_cosine']=float(torch.nn.functional.cosine_similarity(original,seq[:len(original)],dim=-1).mean())
    v['forward_max_absolute_drift']=float((original[:,:64]-seq[:len(original),:64]).abs().max())
    v['backward_mean_cosine']=float(torch.nn.functional.cosine_similarity(original[:,64:],seq[:len(original),64:],dim=-1).mean())
    v['operator_margin_change']=v['operator_margin']-data['original'][j]['operator_margin']
    v['argument_margin_change']=sum(a-b for a,b in zip(v['required_argument_margins'],data['original'][j]['required_argument_margins']))/len(expected)
  records.append(dict(training_index=i,cohort=cohort,variants=data))
summary={}
for cohort in ['exclusive','valid_same_argument']:
 rr=[r for r in records if r['cohort']==cohort];summary[cohort]={}
 for mode in ['original','neutral_footer','unused_name_footer']:
  stats=[]
  for j in range(2):
   vv=[r['variants'][mode][j] for r in rr];stats.append(dict(n=len(vv),exact=sum(v['parse_correct'] for v in vv),operator_only_errors=sum(not v['operator_correct'] and v['required_args_correct'] for v in vv),argument_only_errors=sum(v['operator_correct'] and not v['required_args_correct'] for v in vv),both_errors=sum(not v['operator_correct'] and not v['required_args_correct'] for v in vv),selects_unused_name=sum(v['selects_unused_name'] for v in vv),mean_context_cosine=sum(v['original_token_context_cosine'] for v in vv)/max(1,len(vv)),forward_max_absolute_drift=max([v['forward_max_absolute_drift'] for v in vv],default=0),mean_backward_cosine=sum(v['backward_mean_cosine'] for v in vv)/max(1,len(vv)),mean_operator_margin_change=sum(v['operator_margin_change'] for v in vv)/max(1,len(vv)),mean_argument_margin_change=sum(v['argument_margin_change'] for v in vv)/max(1,len(vv))))
  summary[cohort][mode]=stats
for model,before in zip(m.systems,initial):assert all(torch.equal(v,before[k]) for k,v in model.language.state_dict().items())
OUT.write_text(json.dumps(dict(scope='READONLY TRAIN-only paired original/name-footer/equal-character-length neutral-footer diagnostic. Names from TRAIN only. Valid binary same-argument examples separately. Gold only metrics; no cropping/rules/parameter updates. Context similarity correlational, not causal proof.',summary=summary,records=records,all_expert_weights_bitwise_unchanged=True),ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(summary),flush=True)
