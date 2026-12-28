"""Compare task-level versus value-local placement of the learned absence state."""
from pathlib import Path
import json,torch,hashlib,sys
W=Path(__file__).resolve().parent
code=(W/'select_uncertainty_checkpoint_20261025.py').read_text(encoding='utf-8').split('selected=evaluate(dev)',1)[0]
sys.argv=['calibrate_global_absence_20261025.py',str(W/'absence-calibration-20261025-v1')]
exec(compile(code,'<shared uncertainty evaluation>','exec'))
P=R;R=W/'global-absence-calibration-20261025-v1';R.mkdir(exist_ok=True)
assert not (R/'result.json').exists(),'Preserve previous results'
original=decoder.entry_evidence_projection.weight[:,-1].detach().clone();initial=evaluate(dev);assert evaluate(recent)['correct']==20
key=lambda m:(m['correct'],m['correct_clarifications'],-m['unsafe_first_decisions'],-m['clarification_weighted_loss'],-m['weighted_loss'])
best=initial;gain=1.;use_global=False;history=[]
for candidate in (.25,.5,1.,2.,4.):
 decoder.entry_evidence_absence_global=True
 with torch.no_grad():decoder.entry_evidence_projection.weight[:,-1].copy_(original*candidate)
 metrics=evaluate(dev);retained=evaluate(recent)['correct'];preserved=all(not before or after for before,after in zip(initial['hits'],metrics['hits']))
 row=dict(global_gain=candidate,development=metrics,recent_correct=retained,previous_development_preserved=preserved);history.append(row);print(json.dumps(row),flush=True)
 if preserved and retained==20 and key(metrics)>key(best):best=metrics;gain=candidate;use_global=True
decoder.entry_evidence_absence_global=use_global
with torch.no_grad():decoder.entry_evidence_projection.weight[:,-1].copy_(original*gain)
assert torch.equal(decoder.entry_evidence_projection.weight[:,:-1],base['generator_weights']['entry_evidence_projection.weight'][:,:-1])
cp={**base,'entry_evidence_absence_global':use_global,'absence_global_calibration_gain':gain,'generator_weights':{k:v.detach().cpu().clone() for k,v in decoder.state_dict().items()}}
path=R/'candidate.pt';torch.save(cp,path);(R/'data.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
(R/'selection.json').write_text(json.dumps(dict(global_selected=use_global,gain=gain,history=history,held_used_for_selection=False),indent=2),encoding='utf-8')
answers=[]
for i,row in enumerate(data['held']):
 text=runtime.answer(row['prompt'],decoder_text=row['decoder_prompt'],max_new_tokens=32,evidence_scope=True)['text']
 answers.append(dict(question=row['question'],sources=row['sources'],expected=row['answer'],answer=text,exact=text==row['answer']))
 (R/'held-after.json').write_text(json.dumps(answers,ensure_ascii=False,indent=2),encoding='utf-8')
 if (i+1)%7==0:print(json.dumps(dict(phase='global_absence_held',done=i+1,total=28)),flush=True)
before=json.loads((P/'held-after.json').read_text(encoding='utf-8'));lost=[i for i,(a,b) in enumerate(zip(before,answers)) if a['exact'] and not b['exact']]
result=dict(global_selected=use_global,gain=gain,development_before=initial,development_after=best,recent_correct=evaluate(recent)['correct'],held_before=sum(r['exact'] for r in before),held_after=sum(r['exact'] for r in answers),held_total=len(answers),unsafe_definite_on_unknown=sum(r['expected']=='Doprecyzuj znaczenie.' and r['answer'] in ('Budowla.','Mechanizm.') for r in answers),correct_clarifications=sum(r['expected']=='Doprecyzuj znaczenie.' and r['exact'] for r in answers),clarification_total=8,previous_correct_regression_lost=lost,regression_acceptance_passed=not lost,held_used_for_selection=False,frozen_rules_unchanged=guard.verify(),checkpoint='candidate.pt',sha256=hashlib.sha256(path.read_bytes()).hexdigest(),production_changed=False)
(R/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
