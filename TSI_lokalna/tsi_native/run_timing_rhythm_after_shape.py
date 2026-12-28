"""Follow the shape screening with phase/event timing on the identical parent."""
import json,subprocess,sys,time
from pathlib import Path
W=Path(__file__).resolve().parent;previous=W/'rhythm-search-20261026-v1'
state=W/'RYTM_SYNCHRONIZACJA_20261026.json'
def write(status,**extra):state.write_text(json.dumps(dict(status=status,waiting_for=previous.name,next_run='rhythm-timing-20261026-v1',main_training_changed=False,**extra),ensure_ascii=False,indent=2),encoding='utf-8')
write('waiting_for_shape_screening')
start=time.monotonic()
while not (previous/'result.json').exists():
    if (previous/'STOP').exists() or (W/'STOP_CIAGLEGO_TRENINGU_TSI').exists():write('cancelled_by_stop');raise SystemExit(0)
    if time.monotonic()-start>9000:write('needs_attention_timeout');raise SystemExit(1)
    time.sleep(10)
if (previous/'STOP').exists() or (W/'STOP_CIAGLEGO_TRENINGU_TSI').exists():write('cancelled_by_stop');raise SystemExit(0)
result=json.loads((previous/'result.json').read_text(encoding='utf-8'))
if result['status']!='complete':write('needs_attention_incomplete_screening');raise SystemExit(0)
eligible=[r for r in result['screening'] if r['old_replies_preserved'] and r['scheme'] in ('sine4','sine8','sine16')]
best=max(eligible,key=lambda r:(r['correct'],r['gate_correct'])) if eligible else None
period=int(best['scheme'][4:]) if best else 8
write('starting_timing_screening',period_updates=period,period_selection='best_guarded_screening' if best else 'predeclared_default_8')
code=subprocess.call([sys.executable,'-X','utf8','-B',str(W/'search_tsi_learning_rhythm.py'),
 '--run','rhythm-timing-20261026-v1','--steps','32','--seconds','7200','--timing',
 '--period',str(period),'--reuse-parent-dir',str(previous),'--fade-steps','8','--cooldown-steps','8'],cwd=W)
write('completed' if code==0 else 'failed',exit_code=code)
raise SystemExit(code)
