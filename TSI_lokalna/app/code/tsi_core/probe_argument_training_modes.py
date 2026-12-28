from pathlib import Path
import torch,json,collections
from system import TSISystem
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1);out=ROOT.parents[1]/'outputs/TSI_ARGUMENTY_TRYBY_TRENING_DIAGNOZA.json'
if out.exists():raise RuntimeError('Probe already completed')
mined=torch.load(ROOT/'artifacts/composition_retention_mining/rows.pt',weights_only=True)['rows'];quality=torch.load(ROOT/'artifacts/parser_quality/rows.pt',weights_only=True)['rows'];same=[x for x in quality if x.get('group')=='quality_train_valid_same_args'];rows=[dict(x,diag_group='composition_TRAIN') for x in mined]+[dict(x,diag_group='valid_same_args_TRAIN') for x in same];report={'scope':'READONLY TRAIN only, not TEST names/labels; correct same arguments allowed; no inference masking/rules','arms':{}}
allout=[]
for mode,path in [('source1950',ROOT/'artifacts/best/word_lexical_1950.pt'),('candidate2050',ROOT/'artifacts/composition_replay_comparison/expanded_replay/step_2050.pt')]:
 model=TSISystem(path).language;groups={};correct=[];predictions=[]
 for start in range(0,len(rows),64):
  batch=rows[start:start+64];ps=model.interpret_batch([x['text'] for x in batch])
  for row,p in zip(batch,ps):
   op=LANGUAGE_OPERATORS[row['operator']];count=1 if op in ['READ','NOT'] else 2;expected=[row['text'][row['spans'][h]:row['spans'][h+1]+1] for h in [0,2]][:count];actual=p['arguments'];oc=p['operator']==op;ac=actual==expected;c=oc and ac;correct.append(c);predictions.append(p);g=groups.setdefault(row['diag_group'],collections.Counter());g['n']+=1;g['exact']+=int(c);g['operator_wrong']+=int(not oc);g['args_wrong']+=int(not ac)
   if not ac:
    g['wrong_duplicate']+=int(count==2 and len(actual)==2 and actual[0]==actual[1] and expected[0]!=expected[1]);g['wrong_context_argument']+=int(any(x not in expected for x in actual));g['correct_operator_wrong_args']+=int(oc)
   if count==2 and expected[0]==expected[1]:g['valid_same_arg_exact']+=int(c)
 report['arms'][mode]={'groups':{k:dict(v) for k,v in groups.items()}};allout.append((correct,predictions));print(mode,report['arms'][mode],flush=True)
a,b=allout;lost=[{'TRAINrow':row,'source_parse':a[1][i],'candidate_parse':b[1][i]} for i,row in enumerate(rows) if a[0][i] and not b[0][i]];report['lost_source_correct_TRAIN_cases']=lost;report['lost_count']=len(lost)
store=ROOT/'artifacts/argument_retention_training';store.mkdir(exist_ok=True);tmp=store/'rows.tmp';torch.save({'rows':rows,'source_correct':torch.tensor(a[0]),'candidate_correct':torch.tensor(b[0]),'lost_indices':[i for i in range(len(rows)) if a[0][i] and not b[0][i]],'scope':report['scope']},tmp);tmp.replace(store/'rows.pt');out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print('Lost source correct TRAIN',len(lost),flush=True)
