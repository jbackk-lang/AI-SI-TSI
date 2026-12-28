from pathlib import Path
import datetime,json,shutil,subprocess,sys
W=Path(__file__).resolve().parent
A=Path('C:/Users/jback/Downloads/a').resolve()
stage=(A/'TSI-math-validator-5-Portable-2026.10.23').resolve()
final=(A/'TSI-math-validator-5-Portable').resolve()
assert stage.parent==A and final.parent==A and stage.is_dir()
subprocess.run([sys.executable,'-X','utf8','-B',str(W/'verify_connected_portable.py'),str(stage),'TSI-math-validator-5'],check=True)
report=json.loads((stage/'PORTABLE_VERIFICATION.json').read_text(encoding='utf-8'))
assert report['status']=='passed'
stamp=datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
for component in ('app','tsi_runtime','muz_module'):
    runtime=(stage/component/'runtime').resolve()
    assert runtime.is_relative_to(stage)
    if runtime.exists():
        dest=(A/('TSI-math-validator-5-portable-test-runtime-'+component+'-'+stamp)).resolve()
        assert dest.parent==A
        runtime.rename(dest)
previous=None
if final.exists():
    previous=(A/('TSI-math-validator-5-Portable-previous-'+stamp)).resolve()
    assert previous.parent==A
    final.rename(previous)
    if (previous/'app/runtime').exists():
        shutil.copytree(previous/'app/runtime',stage/'app/runtime',dirs_exist_ok=True,ignore=shutil.ignore_patterns('portable-instance.json','control-*.json','*.log'))
stage.rename(final)
info=json.loads((final/'PACKAGE_INFO.json').read_text(encoding='utf-8'))
info['verification']='passed';info['verified_checks']=len(report['checks'])
(final/'PACKAGE_INFO.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8')
result={'folder':str(final),'previous':str(previous) if previous else None,'verification':'passed','checks':len(report['checks']),'zip_updated':False}
(W/'math-unpacked-update-20261023.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result),flush=True)
