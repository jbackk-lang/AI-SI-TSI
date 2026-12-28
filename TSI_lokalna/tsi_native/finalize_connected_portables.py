"""Verify both standalone stages, preserve old folders, then create clean ZIPs."""
from pathlib import Path
import sys,json,time,subprocess,zipfile,hashlib,shutil,datetime,os
W=Path(__file__).resolve().parent;A=Path('C:/Users/jback/Downloads/a').resolve();DATE='2026.10.23';results=[]
def safe(path):
 path=path.resolve()
 if not path.is_relative_to(A):raise RuntimeError('Package path leaves intended directory')
 return path
def files(root):
 for base,dirs,names in os.walk(root):
  relative=Path(base).relative_to(root)
  # Runtime is user state only at these explicit application roots.
  if relative in (Path('app'),Path('tsi_runtime'),Path('muz_module')):dirs[:]=[d for d in dirs if d!='runtime']
  dirs[:]=[d for d in dirs if d not in ('__pycache__','update-backups','.git','.pytest_cache')]
  for name in names:
   if name.endswith('.pyc'):continue
   yield Path(base)/name
for name in ('TSI-math-validator-5','TSI-MUZ'):
 stage=safe(A/(name+'-Portable-'+DATE))
 while True:
  try:built=json.loads((W/'portable-build-stages-20261023.json').read_text(encoding='utf-8'))
  except (FileNotFoundError,ValueError):built=[]
  if all(any(r['name']==required for r in built) for required in ('TSI-math-validator-5','TSI-MUZ')):break
  time.sleep(10)
 print('Weryfikuję '+name+' bez zewnętrznych katalogów projektów',flush=True)
 test=subprocess.run([sys.executable,'-X','utf8','-B',str(W/'verify_connected_portable.py'),str(stage),name],cwd=W)
 if test.returncode:raise RuntimeError('Portable verification failed: '+name)
 verification=json.loads((stage/'PORTABLE_VERIFICATION.json').read_text(encoding='utf-8'));assert verification['status']=='passed'
 # Preserve smoke-test runtime outside the distributable and source folder.
 for component in ('app','tsi_runtime','muz_module'):
  runtime=safe(stage/component/'runtime')
  if runtime.exists():
   archive=safe(A/(name+'-portable-test-runtime-'+component+'-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')))
   runtime.rename(archive)
 info=json.loads((stage/'PACKAGE_INFO.json').read_text(encoding='utf-8'));info['verification']='passed';info['verified_checks']=len(verification['checks']);info['ocr_engine_bundled']=verification['ocr_engine_bundled']
 section='\n## Rozmiar tej wersji portable — 23.10.2026\n\n'
 section+='| Składnik | MiB |\n|---|---:|\n'
 for component,count in info['components'].items():section+=f'| `{component}` | {count/1048576:.1f} |\n'
 section+='\nMiB = 1 048 576 bajtów. Rozmiary dotyczą dystrybucji z kodem i wagami, bez prywatnych danych wykonania. Dokładną wielkość oraz wynik kontroli podaje `PACKAGE_INFO.json`; rozmiar ZIP i SHA-256 — raport obok archiwów.\n'
 section+='\nOCR obrazów korzysta z systemowego Windows OCR i wymaga dostępnego pakietu językowego Windows. Tesseract nie jest używany. Pliki z warstwą tekstową nie wymagają OCR.\n'
 for target in (stage/'README.md',stage/'app/README.md',A/name/'README.md'):
  body=target.read_text(encoding='utf-8').split('\n## Rozmiar tej wersji portable')[0];target.write_text(body+section,encoding='utf-8')
 for _ in range(3):
  info['unpacked_bytes']=sum(p.stat().st_size for p in files(stage));(stage/'PACKAGE_INFO.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8')
 # Atomic directory renames keep the previous portable and all its data intact.
 final=safe(A/(name+'-Portable'));stamp=datetime.datetime.now().strftime('%Y%m%d-%H%M%S');previous=None
 if final.exists():
  previous=safe(A/(name+'-Portable-previous-'+stamp));final.rename(previous)
  if (previous/'app/runtime').exists():
   shutil.copytree(previous/'app/runtime',stage/'app/runtime',ignore=shutil.ignore_patterns('portable-instance.json','portable-muz.json','control-*.json','*.log'),dirs_exist_ok=True)
 stage.rename(final)
 zip_path=safe(A/(name+'-Portable-Windows-x64.zip'));temporary=safe(A/(name+'-Portable-Windows-x64.building.zip'))
 if temporary.exists():raise RuntimeError('Previous incomplete ZIP must be inspected first')
 print('Pakuję ZIP '+name,flush=True);selected=list(files(final));size=0;last=time.monotonic()
 with zipfile.ZipFile(temporary,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=1,allowZip64=True) as archive:
  for i,p in enumerate(selected,1):
   archive.write(p,arcname=str(Path(final.name)/p.relative_to(final)));size+=p.stat().st_size
   if time.monotonic()-last>30:
    print(json.dumps(dict(phase='zip',application=name,files=i,total=len(selected),processed_MiB=round(size/1048576))),flush=True);last=time.monotonic()
 print('Sprawdzam ZIP '+name,flush=True)
 with zipfile.ZipFile(temporary) as archive:
  assert archive.testzip() is None
  names=archive.namelist()
  for root in ('app/runtime/','tsi_runtime/runtime/','muz_module/runtime/'):
   assert not any(n.startswith(final.name+'/'+root) for n in names)
  assert json.loads(archive.read(final.name+'/PORTABLE_VERIFICATION.json'))['status']=='passed'
 if zip_path.exists():zip_path.rename(safe(A/(name+'-Portable-Windows-x64-previous-'+stamp+'.zip')))
 temporary.rename(zip_path)
 digest=hashlib.sha256()
 with zip_path.open('rb') as stream:
  for block in iter(lambda:stream.read(8*1024*1024),b''):digest.update(block)
 result=dict(application=name,folder=final.name,zip=zip_path.name,zip_bytes=zip_path.stat().st_size,unpacked_distribution_bytes=info['unpacked_bytes'],sha256=digest.hexdigest(),verification='passed',checks=len(verification['checks']),source_and_models=True,new_free_language_weights_deployed=False,ocr_engine_bundled=verification['ocr_engine_bundled'],previous_folder=previous.name if previous else None)
 results.append(result);report=dict(date='2026-10-23',packages=results)
 (A/'PORTABLE_PACKAGES_2026-10-23.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');(W/'portable-packages-final-20261023.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps(result,ensure_ascii=False),flush=True)
