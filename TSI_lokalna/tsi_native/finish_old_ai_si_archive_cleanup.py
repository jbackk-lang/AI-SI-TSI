"""Wait for this approved upload to finish, then perform the requested bounded cleanup."""
import json,subprocess,sys,time
from pathlib import Path
W=Path(__file__).resolve().parent;out=W/'old-ai-si-public-archive-20261027'
state=out/'workflow-state.json';proof=out/'published.json';deadline=time.monotonic()+4*3600
def report(status,**extra):state.write_text(json.dumps(dict(status=status,**extra),ensure_ascii=False,indent=2),encoding='utf-8')
report('upload_in_progress_cleanup_waiting',deletion_authorized=True,current_TSI_protected=True)
while not proof.exists():
    if (out/'STOP_ARCHIVE_CLEANUP').exists():report('cleanup_cancelled');raise SystemExit(0)
    if time.monotonic()>deadline:report('upload_not_confirmed_nothing_deleted');raise SystemExit(1)
    time.sleep(10)
published=json.loads(proof.read_text(encoding='utf-8'))
assert published['repository']=='jbackk-lang/AI-SI-TSI' and published['tag']=='archive-ai-si-2026-10-18' and published['draft'] is False
report('published_cleaning_uploaded_legacy_files',url=published['url'])
code=subprocess.call([sys.executable,'-X','utf8','-B',str(W/'cleanup_published_old_ai_si.py')],cwd=W)
report('complete' if code==0 else 'cleanup_needs_attention',exit_code=code,url=published['url'])
