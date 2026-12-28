from pathlib import Path
import shutil,json,time
W=Path(__file__).resolve().parent;D=W/'demo-release-20261024/TSI-Math-Demo';D.mkdir(parents=True,exist_ok=True)
source=Path('C:/Users/jback/Downloads/a/TSI-math-validator-5-Portable/python');target=D/'python';target.mkdir(exist_ok=True)
for file in source.iterdir():
 if file.is_file() and (file.suffix.lower() in ('.exe','.dll') or file.name in ('LICENSE.txt','python312.zip')):shutil.copy2(file,target/file.name)
ignore=shutil.ignore_patterns('__pycache__','*.pyc','site-packages','test','tests','idlelib','tkinter','turtledemo','ensurepip','venv')
shutil.copytree(source/'Lib',target/'Lib',dirs_exist_ok=True,ignore=ignore)
shutil.copytree(source/'DLLs',target/'DLLs',dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','*_test*','tcl*','tk*','_tkinter*'))
site=target/'Lib/site-packages';site.mkdir(exist_ok=True)
for package in ['sympy','mpmath']:
 shutil.copytree(source/'Lib/site-packages'/package,site/package,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','*.pyc','tests','test','benchmarks'))
licenses=D/'licenses';licenses.mkdir(exist_ok=True);shutil.copy2(source/'LICENSE.txt',licenses/'Python-LICENSE.txt')
for dist in ['sympy-1.14.0.dist-info','mpmath-1.3.0.dist-info']:
 for path in (source/'Lib/site-packages'/dist).rglob('*'):
  if path.is_file() and ('license' in path.name.lower() or 'copying' in path.name.lower()):shutil.copy2(path,licenses/(dist+'-'+path.name))
(target/'python312._pth').write_text('.\nDLLs\nLib\nLib/site-packages\n../app\nimport site\n',encoding='utf-8')
files=[p for p in target.rglob('*') if p.is_file()]
(W/'demo-release-20261024/runtime-copy.json').write_text(json.dumps({'files':len(files),'bytes':sum(p.stat().st_size for p in files),'packages':['sympy','mpmath'],'neural_frameworks_included':False},indent=2),encoding='utf-8')
print(json.dumps({'runtime_files':len(files),'runtime_MB':round(sum(p.stat().st_size for p in files)/1e6,2)}),flush=True)
