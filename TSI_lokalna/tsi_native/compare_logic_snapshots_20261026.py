"""Compare saved raw-generator evaluations, without substituting operator results."""
import json
from pathlib import Path
from balanced_logic_training import balanced_pack,pack_quality
from flexible_logic_curriculum import build_logic

W=Path(__file__).resolve().parent
ids=[r['id'] for r in balanced_pack(build_logic()['dev'])]
results=[]
for path in W.glob('*/latest-logic-dev.json'):
    saved=json.loads(path.read_text(encoding='utf-8'))
    rows=saved['outputs'];by_id={r['id']:r for r in rows}
    if not all(i in by_id for i in ids):continue
    progress=path.with_name('progress.json')
    p=json.loads(progress.read_text(encoding='utf-8')) if progress.exists() else {}
    q=pack_quality([by_id[i] for i in ids])
    results.append(dict(run=path.parent.name,step=p.get('step'),**q,
                        retained_reader=p.get('prior_roles_retained'),
                        retained_language=p.get('language_retained'),
                        retained_decoder=p.get('best_decoder_responses_retained'),
                        required_decoder=p.get('best_decoder_responses_required'),
                        working_checkpoint_exists=path.with_name('latest-training.pt').exists(),
                        raw_predictions_F=sum(r['text']=='F' for r in rows),
                        scope='Saved evaluation; no fresh inference claimed'))
results.sort(key=lambda r:(r['macro_recall'],min(r['recall'].values()),r['correct']),reverse=True)
report=dict(comparison='Same 60 dev prompts; 20 per truth value',snapshots=results,
            any_passed=any(r['passed'] for r in results))
(W/'POROWNANIE_STARSZYCH_WAG_LOGIKI_20261026.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False,indent=2))
