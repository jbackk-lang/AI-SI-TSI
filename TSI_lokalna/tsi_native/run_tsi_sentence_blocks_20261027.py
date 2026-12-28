"""Continue one weight lineage while independent legacy archiving runs."""
import json,os,subprocess,sys,time
from pathlib import Path
W=Path(__file__).resolve().parent;state=W/'CIAGLY_TRENING_TSI.json'
control=W/'SENTENCE_CONTINUATION_20261027.json'
def report(status,**extra):
    control.write_text(json.dumps(dict(status=status,controller_pid=os.getpid(),single_training_lineage=True,**extra),indent=2),encoding='utf-8')
report('waiting_for_current_block')
while True:
    if (W/'STOP_CIAGLEGO_TRENINGU_TSI').exists():report('stopped_by_user');raise SystemExit(0)
    current=json.loads(state.read_text(encoding='utf-8-sig'))
    if current['status']=='sentence_foundation_finished_review_needed':break
    if current['status']!='training_sentence_foundation':raise RuntimeError('Unexpected training state; do not start another learner')
    time.sleep(5)
for number in (4,5,6):
    if (W/'STOP_CIAGLEGO_TRENINGU_TSI').exists():report('stopped_by_user');break
    run=f'tsi-sentence-foundation-20261027-r{number}'
    assert not (W/run).exists()
    report('continuing_from_latest_weights',run=run)
    process=subprocess.Popen([sys.executable,'-X','utf8','-B',str(W/'train_tsi_sentences_20261027.py'),'--run',run,'--steps','48'],cwd=W)
    code=process.wait()
    if code:report('needs_attention',run=run,exit_code=code);raise SystemExit(code)
else:report('bounded_continuation_finished')
