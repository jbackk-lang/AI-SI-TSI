"""Train the adapted information encoder, then a matched classical control."""
import json,os,subprocess,sys,time
from pathlib import Path

W=Path(__file__).resolve().parent;state=W/'CIAGLY_TRENING_TSI.json';stop=W/'STOP_CIAGLEGO_TRENINGU_TSI'
assert not stop.exists(),'Respect the user stop marker'
source=W/'tsi-clean-identity-20261027-v1/latest-training.pt'
assert source.exists() and (source.parent/'result.json').exists()
record=dict(status='starting_timdr_adaptation',current_run='',previous_run=source.parent.name,
    controller_pid=os.getpid(),round_number=0,from_scratch=True,continuation_of_clean_model=True,
    current_focus='BUF_read_only',old_weights_loaded=False,source_roles_S1_S2=False,
    fixed_logic_and_set_rules=True,exact_mathematics=True,foundation_basics=True,
    association_lessons_enabled=False,larger_sets_enabled=False,balanced_classes=True,
    production_changed=False,continuous_until_stop=False,stop_marker=stop.name,
    qualification_requires='60/60 dev AND 9/9 held',matched_curriculum=True,
    decoder_attention='classical causal Transformer')
results=[]
def report(status,**extra):
    record.update(status=status,**extra)
    state.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(record,ensure_ascii=False),flush=True)
for index,(variant,timdr) in enumerate([('timdr',True),('control',False)],1):
    if stop.exists():report('stopped_by_user');break
    run='tsi-'+variant+'-identity-20261027-v1'
    assert not (W/run).exists()
    record.update(current_run=run,round_number=index,timdr_encoder=timdr,
                  encoder_attention='TIMDR four streams' if timdr else 'classical control')
    command=[sys.executable,'-X','utf8','-B',str(W/'train_tsi_clean_20261027.py'),
      '--run',run,'--resume',str(source),'--identity-first','--identity-contrastive']
    if timdr:command.append('--timdr')
    report('starting_variant',variant=variant)
    child=subprocess.Popen(command,cwd=W)
    observer=subprocess.Popen([sys.executable,'-X','utf8','-B',str(W/'tsi_clean_error_report.py'),'--run',run,'--watch'],cwd=W)
    report('training_variant',training_pid=child.pid)
    while child.poll() is None:
        if stop.exists() and (W/run).exists():(W/run/'STOP').write_text('User stopped TIMDR comparison.',encoding='utf-8')
        time.sleep(2)
    if child.returncode:report('variant_failed',exit_code=child.returncode);break
    result=json.loads((W/run/'result.json').read_text(encoding='utf-8'))
    assessment=json.loads((W/run/'foundation-assessment.json').read_text(encoding='utf-8'))
    qualified=(W/run/'passed-foundation.pt').exists() and assessment.get('qualified') is True
    results.append(dict(variant=variant,run=run,result=result,qualified=qualified,
                        final_assessment={k:v for k,v in assessment.items() if k not in ('outputs','timdr_streams')}))
    report('variant_completed',variant=variant,qualified=qualified)
    if qualified:
        comparison=subprocess.Popen([sys.executable,'-X','utf8','-B',str(W/'compare_tsi_clean_notation.py'),'--run',run],cwd=W)
        report('comparing_notation',comparison_pid=comparison.pid);comparison.wait()
else:
    (W/'POROWNANIE_TIMDR_KLASYCZNY_20261027.json').write_text(json.dumps(dict(variants=results,
        identical_source_checkpoint=str(source.relative_to(W)),same_training_inputs=True,
        important_difference='TIMDR variant additionally receives modal-state supervision; this compares whole variants, not an isolated proof about geometry.',
        production_changed=False),ensure_ascii=False,indent=2),encoding='utf-8')
    timdr_result=next(r for r in results if r['variant']=='timdr')
    report('comparison_completed' if timdr_result['qualified'] else 'timdr_foundation_not_yet_qualified',
           timdr_qualified=timdr_result['qualified'])
