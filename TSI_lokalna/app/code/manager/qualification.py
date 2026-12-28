"""Automatic post-training gate. No promotion merely from a higher total score."""
from trial import *
from protected_expansion import RUN, RESULT

def main():
    report_path=RESULT/'report.json'
    if not report_path.exists():raise RuntimeError('Training has not finished')
    report=json.loads(report_path.read_text(encoding='utf-8'))
    tests=report['evaluations']['safe']
    conditions={
      'trained_state_selected':report['safe_step']>0,
      'new_combinations_at_least_95_percent':tests['fresh_generated_final']['candidate_correct']/tests['fresh_generated_final']['n']>=.95,
      'no_lost_new_source_correct':tests['fresh_generated_final']['lost']==0,
      'no_old_retention_losses':tests['old_retention']['lost']==0,
      'no_initial_phrase_losses':tests['revealed_initial_forms']['lost']==0,
      'no_initial_challenge_losses':tests['revealed_initial_challenge']['lost']==0,
      'no_capacity_diagnostic_losses':tests['revealed_capacity_final']['lost']==0,
      'source_weights_preserved':report['protected_sources_unchanged'] and report['old_subnetwork_weights_bitwise_unchanged'],
    }
    passed=all(conditions.values())
    result=dict(status='qualified_for_integration_test' if passed else 'rejected_for_promotion',conditions=conditions,
      selected_step=report['safe_step'],checkpoint=str(RUN/'safe.pt'),checkpoint_sha=sha(RUN/'safe.pt'),
      next_action='Run fresh real-validator integration tasks before any runtime selection' if passed else 'Keep candidate separate; no activation or blind extension of this training series',
      scope='Automatic gate for this narrow task router; no claim of general TSI readiness')
    save_json(RESULT/'qualification.json',result)
    print(json.dumps(result,ensure_ascii=False),flush=True)

if __name__=='__main__':main()
