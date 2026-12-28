from pathlib import Path
import json,torch
from language_selector import LanguageSelector
ROOT=Path(__file__).parent;torch.set_num_threads(1);OUT=ROOT.parents[1]/'outputs/TSI_SELEKTOR_DANE_RETENCJA_STARY_TEST.json'
if OUT.exists():raise RuntimeError('Existing report; do not duplicate')
rows=json.loads((ROOT/'artifacts/projected_selector_small_validation_frozen.json').read_text(encoding='utf-8'));old=json.loads((ROOT.parents[1]/'outputs/TSI_KONTEKST_SELEKTOR_MALY_TEST.json').read_text(encoding='utf-8'))
sourcepath=list(old['arms'])[0];parentpath=list(old['arms'])[-1];baseline=old['arms'][sourcepath];parent=old['arms'][parentpath]
report=dict(scope='SAME revealed750fixture retention diagnostic, NOT new independent sample. Source/parent arrays from completed previous validation; no TEST labels trained or threshold adjusted.',arms={sourcepath:baseline,parentpath:parent})
for arm in ['control','augmented']:
 path=ROOT/'artifacts/projected_selector_retention_repair'/arm/'calibrated.pt';model=LanguageSelector.from_checkpoint(path);parsed=[]
 for begin in range(0,len(rows),64):parsed.extend(model.interpret_batch([r['instruction'] for r in rows[begin:begin+64]]))
 groups={};answers=[];semantic=[]
 for row,q in zip(rows,parsed):
  result=model.answer_parsed(row['facts'],q);answer=['prawda','fałsz','nieznane'].index(result['answer']);o=q['operator']==row['operator'];expected=row['arguments'][:1] if row['operator'] in ['READ','NOT'] else row['arguments'];a=q['arguments']==expected
  g=groups.setdefault(row['group'],dict(n=0,operator=0,arguments=0,exact_parse=0,answer=0,errors=0));g['n']+=1;g['operator']+=o;g['arguments']+=a;g['exact_parse']+=o and a;g['answer']+=answer==row['gold'];answers.append(answer);semantic.append(o and a and answer==row['gold'])
 result=dict(groups=groups,answers=answers,semantic_correct=semantic,lost=sum(b==r['gold'] and c!=r['gold'] for b,c,r in zip(baseline['answers'],answers,rows)),gained=sum(b!=r['gold'] and c==r['gold'] for b,c,r in zip(baseline['answers'],answers,rows)),lost_semantic_correct=sum(b and not c for b,c in zip(baseline['semantic_correct'],semantic)),gained_semantic_correct=sum(not b and c for b,c in zip(baseline['semantic_correct'],semantic)),lost_semantic_vs_parent=sum(b and not c for b,c in zip(parent['semantic_correct'],semantic)),gained_semantic_vs_parent=sum(not b and c for b,c in zip(parent['semantic_correct'],semantic)))
 report['arms'][str(path)]=result;OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(arm,dict(answers=sum(g['answer'] for g in groups.values()),parse=sum(g['exact_parse'] for g in groups.values()),lost=result['lost'],gain=result['gained'],semantic_lost=result['lost_semantic_correct'],semantic_gain=result['gained_semantic_correct'],parent_semantic_lost=result['lost_semantic_vs_parent']),flush=True)
