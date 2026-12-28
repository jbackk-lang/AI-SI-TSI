from pathlib import Path
import time,subprocess,sys,json
W=Path(__file__).resolve().parent;R=W/'contrastive-reference-rehearsal-20261023-v1'
log=R/'finalization.log'
deadline=time.monotonic()+1800
while not (R/'report.json').exists() and time.monotonic()<deadline:
    time.sleep(5)
if not (R/'report.json').exists():
    (R/'finalization-status.json').write_text(json.dumps({'complete':False,'reason':'Training report not produced within 30 minutes; previous accepted weights retained.'}),encoding='utf-8')
    raise SystemExit(1)
with log.open('w',encoding='utf-8') as stream:
    for script in ('compare_contrastive_fixed_loss.py','register_contrastive_rehearsal.py'):
        result=subprocess.run([sys.executable,'-X','utf8','-B',str(W/script)],cwd=W,stdout=stream,stderr=subprocess.STDOUT)
        stream.flush()
        if result.returncode: raise SystemExit(result.returncode)
(R/'finalization-status.json').write_text(json.dumps({'complete':True,'application_deployed':False}),encoding='utf-8')
print('Fixed-set loss comparison and research-weight qualification saved.',flush=True)
