"""Delete only the approved old files included in the completed public release."""
import json,shutil,subprocess,sys
from pathlib import Path
W=Path(__file__).resolve().parent;OUT=W/'old-ai-si-public-archive-20261027'
SOURCE=Path('C:/Users/jback/Downloads/a/AI-SI-TSI/archiwum/AI-SI_2026-10-18').resolve()
proof=json.loads((OUT/'published.json').read_text(encoding='utf-8'))
assert proof['repository']=='jbackk-lang/AI-SI-TSI' and proof['draft'] is False
manifest=json.loads((OUT/'MANIFEST.json').read_text(encoding='utf-8'))
plan=json.loads((OUT/'local-cleanup-plan.json').read_text(encoding='utf-8'))
assert Path(plan['source_root']).resolve()==SOURCE
assets={a['name']:a for a in proof['assets']}
for package in manifest['packages']:
    for part in package['parts']:
        assert assets[part['name']]['state']=='uploaded' and assets[part['name']]['bytes']==part['bytes']
before=shutil.disk_usage(SOURCE).free;deleted=[];kept=[]
for entry in plan['files']:
    path=SOURCE/entry['path'];absolute=path.resolve()
    if not absolute.is_relative_to(SOURCE) or absolute==SOURCE:raise ValueError('Cleanup path outside approved legacy root')
    if not path.exists():continue
    stat=path.stat()
    if stat.st_size!=entry['bytes'] or stat.st_mtime_ns!=entry['mtime_ns']:
        kept.append(dict(path=entry['path'],reason='changed since packaging'));continue
    path.unlink();deleted.append(dict(path=entry['path'],bytes=entry['bytes']))
zip_deleted=[]
for package in manifest['packages']:
    for part in package['parts']:
        path=(OUT/part['name']).resolve()
        if not path.is_relative_to(OUT.resolve()) or path.parent!=OUT.resolve():raise ValueError('Archive deletion outside staging')
        if path.exists():path.unlink();zip_deleted.append(part['name'])
after=shutil.disk_usage(SOURCE).free
result=dict(release_url=proof['url'],deleted_source_files=len(deleted),deleted_source_bytes=sum(x['bytes'] for x in deleted),
    deleted_zip_parts=len(zip_deleted),actual_free_space_change_bytes=after-before,kept_changed_files=kept,
    current_TSI_untouched=True,private_data_untouched=True,redownload_and_restore_tests_skipped_at_user_request=True)
(OUT/'cleanup-result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False),flush=True)
documentation=subprocess.run([sys.executable,'-X','utf8','-B',str(W/'update_archive_readme_status.py')],cwd=W,check=False)
result['readme_status_update_exit_code']=documentation.returncode
(OUT/'cleanup-result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
