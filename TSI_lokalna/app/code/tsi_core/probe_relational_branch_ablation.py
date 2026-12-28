from pathlib import Path
import torch,json
from system import TSISystem
from word_relational_residual import WordRelationalResidual
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1);OUT=ROOT.parents[1]/'outputs/TSI_RELACJE_GALEZIE_DIAGNOZA.json'
if OUT.exists():raise RuntimeError('Completed branch diagnosis exists')
core=TSISystem(ROOT/'artifacts/best/word_operator_control_50.pt');teacher=core.language;oldrows=json.loads((ROOT/'artifacts/operator_guard_small_validation_frozen.json').read_text(encoding='utf-8'));baseold=next(iter(json.loads((ROOT.parents[1]/'outputs/TSI_OPERATORY_GUARD_MALY_TEST.json').read_text(encoding='utf-8'))['arms'].values()));held=torch.load(ROOT/'artifacts/local_argument_comparison/schedule.pt',weights_only=True)['held_rows'];report=dict(scope='READONLY factorized NEWresidual ablation. Source/op-only/args-only/both; no parameterupdates or hidden gold inference selection. Held-nameTRAINfamily transfer exactparse only, OLD750revealed retention genuineparse+NNanswer. Not final independent modelselection. Delta scale/margin diagnostics not calibration.',arms={})
def expected(r,old):return (r['arguments'][:1] if r['operator'] in ['READ','NOT'] else r['arguments']) if old else [r['text'][a:b+1] for a,b in [r['spans'][:2],r['spans'][2:]]][:1 if r['operator'] in [0,6] else 2]
for arm in ['token_local','relational']:
 cp=torch.load(ROOT/'artifacts/relational_comparison'/arm/'step_50.pt',weights_only=True);model=WordRelationalResidual(teacher.memory);model.load_trainable_state(cp['weights']);model.relational_enabled=cp['relational_enabled'];model.eval();splits={}
 for split,rows in [('held_names',held),('old_retention',oldrows)]:
  old=split=='old_retention';parsed={k:[] for k in ['source','op_only','args_only','both']};scales=[]
  with torch.no_grad():
   for start in range(0,len(rows),64):
    rr=rows[start:start+64];texts=[r['instruction'] if old else r['text'] for r in rr];o0,p0,t0=teacher(texts);o,p,t=model(texts);od=model.context_states['relation_operator_delta'];pd=model.context_states['relation_argument_delta']
    for j,r in enumerate(rr):
     gold=LANGUAGE_OPERATORS.index(r['operator']) if old else r['operator'];wrong=o0[j].clone();wrong[gold]=-1e4;scales.append(dict(source_operator_correct=int(o0[j].argmax())==gold,source_gold_margin=float(o0[j,gold]-wrong.max()),operator_delta_norm=float(od[j].norm()),argument_delta_max=float(pd[j].abs().max())))
    for mode,oo,pp in [('source',o0,p0),('op_only',o,p0),('args_only',o0,p),('both',o,p)]:
     for j,r in enumerate(rr):
      op=LANGUAGE_OPERATORS[int(oo[j].argmax())];n=1 if op in ['READ','NOT'] else 2;arguments=[t[j][int(k)][0] for k in pp[j].argmax(-1)[:n]];req=[t[j][int(k)][0] for k in pp[j].argmax(-1)[:len(expected(r,old))]];parsed[mode].append(dict(operator=op,arguments=arguments,required_correct=req==expected(r,old)))
  arrays={}
  for mode,preds in parsed.items():
   exact=[];args=[];ops=[];answers=[];sem=[]
   for i,(r,q) in enumerate(zip(rows,preds)):
    goodop=q['operator']==(r['operator'] if old else LANGUAGE_OPERATORS[r['operator']]);goodarg=q['required_correct'];goodparse=goodop and q['arguments']==expected(r,old);ops.append(goodop);args.append(goodarg);exact.append(goodparse)
    if old:
     answer=baseold['answers'][i] if mode=='source' else ['prawda','fałsz','nieznane'].index(core.answer_parsed(r['facts'],q)['answer']);answers.append(answer);sem.append(goodparse and answer==r['gold'])
   arrays[mode]=dict(operator=ops,arguments=args,exact=exact,answers=answers,semantic=sem)
  summary={}
  for mode,v in arrays.items():
   baseline=arrays['source'];s=dict(n=len(rows),operator=sum(v['operator']),arguments=sum(v['arguments']),exact=sum(v['exact']),parse_lost=sum(a and not b for a,b in zip(baseline['exact'],v['exact'])),parse_gained=sum(not a and b for a,b in zip(baseline['exact'],v['exact'])))
   if old:s.update(answers=sum(a==r['gold'] for a,r in zip(v['answers'],rows)),semantic=sum(v['semantic']),semantic_lost=sum(a and not b for a,b in zip(baseline['semantic'],v['semantic'])),semantic_gained=sum(not a and b for a,b in zip(baseline['semantic'],v['semantic'])))
   summary[mode]=s
  splits[split]=dict(summary=summary,arrays=arrays,scales=scales);print(json.dumps(dict(arm=arm,split=split,summary=summary)),flush=True)
 report['arms'][arm]=splits
OUT.write_text(json.dumps(report,indent=2),encoding='utf-8')
