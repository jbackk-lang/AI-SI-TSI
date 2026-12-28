from pathlib import Path
import torch,json,hashlib
from system import TSISystem
from word_local_argument_residual import WordLocalArgumentResidual
ROOT=Path(__file__).parent;torch.set_num_threads(1);OUT=ROOT.parents[1]/'outputs/TSI_ARGUMENTY_LOKALNE_RETENCJA.json';STORE=ROOT/'artifacts/local_argument_comparison'
if OUT.exists():raise RuntimeError('Completed retention exists')
rows=json.loads((ROOT/'artifacts/operator_guard_small_validation_frozen.json').read_text(encoding='utf-8'));old=json.loads((ROOT.parents[1]/'outputs/TSI_OPERATORY_GUARD_MALY_TEST.json').read_text(encoding='utf-8'));baseline=next(iter(old['arms'].values()));source=ROOT/'artifacts/best/word_operator_control_50.pt';core=TSISystem(source);sha=hashlib.sha256(source.read_bytes()).hexdigest();report=dict(scope='READONLY retention on OLD revealed750fixture; not final independent generalization. Existing source answer/semantic arrays reused unchanged. All answers from frozen NN memory/logic. New model explicitly instantiated, never silently loaded as oldkind.',source_sha=sha,fixture=str(ROOT/'artifacts/operator_guard_small_validation_frozen.json'),arms={})
for arm in ['native_control','shared_local']:
 cp=torch.load(STORE/arm/'step_50.pt',weights_only=True);assert cp['source_sha']==sha
 if arm=='native_control':model=TSISystem(STORE/arm/'step_50.pt').language
 else:model=WordLocalArgumentResidual(core.language.memory);model.load_trainable_state(cp['weights']);model.eval()
 parsed=[]
 for start in range(0,len(rows),64):parsed.extend(model.interpret_batch([r['instruction'] for r in rows[start:start+64]]))
 answers=[];semantic=[];groups={}
 for i,(r,p) in enumerate(zip(rows,parsed)):
  out=core.answer_parsed(r['facts'],p);answer=['prawda','fałsz','nieznane'].index(out['answer']);expected=r['arguments'][:1] if r['operator'] in ['READ','NOT'] else r['arguments'];op=p['operator']==r['operator'];args=p['arguments']==expected;good=answer==r['gold'];answers.append(answer);semantic.append(op and args and good);g=groups.setdefault(r['group'],dict(n=0,exact=0,arguments=0,answer=0));g['n']+=1;g['exact']+=op and args;g['arguments']+=args;g['answer']+=good
 result=dict(groups=groups,answers=answers,semantic_correct=semantic,lost=sum(b==r['gold'] and a!=r['gold'] for b,a,r in zip(baseline['answers'],answers,rows)),gained=sum(b!=r['gold'] and a==r['gold'] for b,a,r in zip(baseline['answers'],answers,rows)),semantic_lost=sum(b and not a for b,a in zip(baseline['semantic_correct'],semantic)),semantic_gained=sum(not b and a for b,a in zip(baseline['semantic_correct'],semantic)));report['arms'][arm]=result;print(json.dumps(dict(arm=arm,groups=groups,lost=result['lost'],gained=result['gained'],semantic_lost=result['semantic_lost'],semantic_gained=result['semantic_gained'])),flush=True)
assert hashlib.sha256(source.read_bytes()).hexdigest()==sha;OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
