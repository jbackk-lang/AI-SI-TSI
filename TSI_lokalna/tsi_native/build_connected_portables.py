from pathlib import Path
import os,shutil,json,datetime,hashlib
W=Path(__file__).resolve().parent;A=Path('C:/Users/jback/Downloads/a').resolve();template=A/'TSI-math-validator-5-Portable';core=A/'AI-SI-TSI/TSI/integrated_math';date='2026.10.23'
SKIP={'.git','.venv','runtime','outputs','training','backups','update-backups','__pycache__','.pytest_cache','wyciagi','dane','wyniki','modele'}
PRIVATE={'.python-path','.python-extra-path','.muz_salt','.env','.env.local','profil.json','umowy.json','ustawienia.json','mapowanie.json','formaty.json'}
def selected(root):
 for base,dirs,files in os.walk(root):
  dirs[:]=sorted(d for d in dirs if d not in SKIP)
  for name in sorted(files):
   p=Path(base)/name;rel=p.relative_to(root)
   if name.endswith(('.pyc','.sqlite-wal','.sqlite-shm')) or name in PRIVATE or name.startswith('.env.'):continue
   if len(rel.parts)==1 and name.endswith(('.sqlite','.db','.log')):continue
   yield p,rel
def copy(root,target):
 count=0;size=0
 for source,relative in selected(root):
  path=target/relative;path.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,path);count+=1;size+=source.stat().st_size
  if count%1000==0:print(json.dumps(dict(phase='copy',target=target.name,files=count,MiB=round(size/1048576))),flush=True)
 print(json.dumps(dict(phase='copied',target=target.name,files=count,bytes=size)),flush=True)
 return size
def total(root):return sum(p.stat().st_size for p in root.rglob('*') if p.is_file())
results=[]
for name in ('TSI-math-validator-5','TSI-MUZ'):
 target=A/(name+'-Portable-'+date)
 if target.exists():raise RuntimeError('Existing stage must not be overwritten: '+str(target))
 target.mkdir();print('Buduję '+name,flush=True)
 copy(A/name,target/'app');copy(core,target/'tsi_runtime');copy(template/'python',target/'python')
 if name=='TSI-math-validator-5':
  for part in ('muz','prereg'):
   copy(A/'TSI-MUZ'/part,target/'muz_module'/part)
  shutil.copy2(A/'TSI-MUZ/bridge.py',target/'muz_module/bridge.py');muz_relative='../muz_module'
  shutil.copy2(A/name/'tools/portable_launcher.py',target/'portable_launcher.py')
 else:
  muz_relative='../app';shutil.copy2(W/'muz_portable_launcher.py',target/'portable_launcher.py')
 # All application links remain inside this package.
 (target/'app/tsi_math_service.json').write_text(json.dumps({'schema':'tsi.math/1','root':'../tsi_runtime'},indent=2),encoding='utf-8')
 (target/'app/tsi_modules.json').write_text(json.dumps({'math_manager':'../tsi_runtime/code/manager','signal_root':'../tsi_runtime/code/tsi_universal','muz_root':'.' if name=='TSI-MUZ' else '../muz_module'},indent=2),encoding='utf-8')
 (target/'tsi_runtime/tsi_modules.json').write_text(json.dumps({'math_manager':'code/manager','signal_root':'code/tsi_universal','muz_root':muz_relative},indent=2),encoding='utf-8')
 (target/'app/.python-path').write_text('..\\python\\python.exe',encoding='ascii')
 for bat,args in [('START.bat',''),('ZATRZYMAJ.bat','--stop')]:
  content='@echo off\r\ncd /d "%~dp0"\r\nset "PYTHONPATH="\r\nset "PYTHONHOME="\r\nset "PYTHONNOUSERSITE=1"\r\nset "PYTHONUTF8=1"\r\n"%~dp0python\\python.exe" -E -s -B "%~dp0portable_launcher.py" '+args+'\r\nif errorlevel 1 pause\r\n'
  (target/bat).write_bytes(content.encode('ascii'))
 shutil.copy2(target/'app/README.md',target/'README.md')
 notice=f'{name} Portable — Windows x64 — 23.10.2026\n\nRozpakuj cały katalog. Uruchom START.bat. Zatrzymanie: ZATRZYMAJ.bat.\nKod: app oraz tsi_runtime. Python i biblioteki: python.\nModele są dołączone; inne katalogi projektów nie są potrzebne.\nDane lokalne powstają w app/runtime. Przenoś cały folder.\nNowe eksperymentalne wagi swobodnej rozmowy nie są wdrożone.\nSzczegóły i aktualny zakres: README.md. Weryfikacja: PORTABLE_VERIFICATION.json.\n'
 (target/'CZYTAJ_README.txt').write_text(notice,encoding='utf-8-sig')
 model=target/'tsi_runtime/tsi_shared/artifacts/shared_evidence/model.pt';meta=json.loads((model.parent/'active.json').read_text(encoding='utf-8'))
 assert hashlib.sha256(model.read_bytes()).hexdigest()==meta['sha256']
 info=dict(name=name+'-Portable',version=date,platform='Windows x64',full_application_source=True,models_included=True,external_project_directories_required=False,active_evidence_model=meta['model_id'],active_evidence_parameters=meta['parameters'],evidence_checkpoint_bytes=model.stat().st_size,new_free_language_weights_deployed=False,components={n:total(target/n) for n in ('app','tsi_runtime','python')},verification='pending')
 if (target/'muz_module').exists():info['components']['muz_module']=total(target/'muz_module')
 (target/'PACKAGE_INFO.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8')
 for _ in range(3):
  info['unpacked_bytes']=total(target);(target/'PACKAGE_INFO.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8')
 results.append(dict(name=name,stage=str(target),info=info));(W/'portable-build-stages-20261023.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8');print('Zbudowano '+name,flush=True)
