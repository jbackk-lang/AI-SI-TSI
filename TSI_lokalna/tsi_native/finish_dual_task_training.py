"""Finish the already running training by checking historical compatibility."""
from pathlib import Path
import sys,time,json,subprocess
W=Path(__file__).resolve().parent;O=W/'dual-task-head-v2-2026-10-22'
start=time.monotonic()
while not (O/'report.json').exists():
    if time.monotonic()-start>1200:raise SystemExit('Training report timeout; no model replacement performed')
    time.sleep(3)
result=subprocess.run([sys.executable,'-X','utf8','-B',str(W/'qualify_dual_task_head_v2.py')],cwd=W)
if result.returncode:raise SystemExit(result.returncode)
r=json.loads((O/'qualification.json').read_text(encoding='utf-8'))
print(json.dumps({'training_finished':True,'qualified':r['qualified'],'applications_changed':False}),flush=True)
