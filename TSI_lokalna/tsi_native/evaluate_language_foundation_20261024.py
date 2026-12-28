"""Inspect actual NN replies, tied-weight invariants, and held-out wording."""
import json,time,sys,torch
from unified_conversation_runtime import W,APP,load_variant
torch.set_num_threads(1)
R=W/'language-foundation-20261024-v1/run-2';DATA=R.parent
variant,record=load_variant(run='language-foundation-20261024-v1/run-2')
data=json.loads((DATA/'dataset.json').read_text(encoding='utf-8'))
cases=[r for r in data['train'] if r['stage']==0]+data['held_out']
sys.path.append(str(APP))
from language_service import LanguageService
from meaning_solver import MeaningSolver
solver=MeaningSolver(LanguageService(APP).morphology())
rows=[]
for row in cases:
    started=time.monotonic();result,state=variant.reply(row['user'],max_new_tokens=96)
    rows.append(dict(split='rehearsal' if row['stage']==0 and row in data['train'] else 'held_out',user=row['user'],
        expected=row['answer'],actual=result['answer'],seconds=round(time.monotonic()-started,3),response=result,
        exact=result['answer']==row['answer'],stage=row['stage']))
    if row['stage']==1:
        audit=solver.audit(row['answer'],result['answer'])
        proposed=audit['candidate_matrix'];expected=audit['source_matrix']
        rows[-1]['semantic_correct']=bool(audit['state']=='supported' and proposed['complete'] and len(proposed['frames'])==len(expected['frames'])==1)
        rows[-1]['semantic_audit']=audit
    (R/'evaluation.json').write_text(json.dumps(dict(provenance=record,rows=rows),ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(split=rows[-1]['split'],user=row['user'],answer=result['answer'],exact=rows[-1]['exact']),ensure_ascii=False),flush=True)
cp=torch.load(R/record['checkpoint'],weights_only=True,map_location='cpu')
seed=torch.load(R/'seed.pt',weights_only=True,map_location='cpu')
a=seed['generator_weights'];b=cp['generator_weights']
invariants=dict(input_embedding_unchanged=torch.equal(a['embedding.weight'],b['embedding.weight']),
    output_changed=not torch.equal(a['output.weight'],b['output.weight']),
    output_input_are_now_different=not torch.equal(b['embedding.weight'],b['output.weight']),
    old_gates_unchanged=torch.equal(a['cross_gate'][:4],b['cross_gate'][:4]),
    original_layers_unchanged=all(torch.equal(value,b[name]) for name,value in a.items() if name.startswith(('blocks.','cross_attention.','cross_norm.')) and int(name.split('.')[1])<4),
    source_encoder_weights_unchanged=all(torch.equal(value,cp['encoder_checkpoint']['weights'][name]) for name,value in seed['encoder_checkpoint'].get('weights',{}).items()) if isinstance(seed['encoder_checkpoint'].get('weights'),dict) else 'see_training_guard')
(R/'weight-check.json').write_text(json.dumps(invariants,indent=2),encoding='utf-8')
summary=dict(rehearsal_exact=sum(r['exact'] for r in rows if r['split']=='rehearsal'),rehearsal_total=8,
    held_exact=sum(r['exact'] for r in rows if r['split']=='held_out'),held_total=len(data['held_out']),
    held_grammar_semantic=sum(r.get('semantic_correct',False) for r in rows),held_grammar_total=sum(r['stage']==1 for r in rows),
    highest_training_stage=record['highest_stage_reached'],weight_checks=invariants,
    note='Some held-out cases belong to a later teaching stage if the mastery gate was not reached; literal answers are preserved.')
(R/'evaluation-summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
print(json.dumps(summary),flush=True)
