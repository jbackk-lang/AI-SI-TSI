from pathlib import Path
import datetime,hashlib,json,os,shutil
import argparse,sys,sysconfig
parser=argparse.ArgumentParser()
parser.add_argument('--source',type=Path,default=Path(__file__).resolve().parents[1])
parser.add_argument('--target',type=Path)
parser.add_argument('--python-base',type=Path,default=Path(sys.base_prefix))
parser.add_argument('--packages',type=Path,default=Path(sysconfig.get_paths()['purelib']))
args=parser.parse_args()
SOURCE=args.source.resolve()
TARGET=args.target.resolve() if args.target else SOURCE.with_name(SOURCE.name+'-Portable')
BASE=args.python_base.resolve()
PACKAGES=args.packages.resolve()
SRC=Path(__file__).parent
if TARGET.exists():raise SystemExit('Portable target already exists; refusing to overwrite: '+str(TARGET))
TARGET.mkdir();app=TARGET/'app';python=TARGET/'python'
print('Copying full application source, models and documentation...',flush=True)
def app_ignore(path,names):return [n for n in names if n in ('.git','runtime','__pycache__','.venv','.python-path','.pytest_cache') or n.endswith('.pyc')]
shutil.copytree(SOURCE,app,ignore=app_ignore)
print('Copying standalone Python runtime...',flush=True)
def runtime_ignore(path,names):
    result=[n for n in names if n in ('__pycache__','Doc','Scripts','include','libs') or n.endswith('.pyc')]
    if Path(path)==BASE/'Lib':result+=['site-packages']
    return result
shutil.copytree(BASE,python,ignore=runtime_ignore)
print('Copying installed dependencies and their licences...',flush=True)
shutil.copytree(PACKAGES,python/'Lib/site-packages',ignore=lambda p,ns:[n for n in ns if n=='__pycache__' or n.startswith('__editable__') or n.endswith('.pyc')],dirs_exist_ok=True)
for name in ('msvcp140.dll','msvcp140_1.dll','msvcp140_2.dll','vcomp140.dll','concrt140.dll'):
    file=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32'/name
    if file.is_file():shutil.copy2(file,python/name)
shutil.copy2(SRC/'portable_launcher.py',TARGET/'portable_launcher.py')
(TARGET/'START.bat').write_text('@echo off\r\ncd /d "%~dp0"\r\nset "PYTHONPATH="\r\nset "PYTHONHOME="\r\nset "PYTHONNOUSERSITE=1"\r\nset "PYTHONUTF8=1"\r\n"%~dp0python\\python.exe" -E -s -B "%~dp0portable_launcher.py"\r\nif errorlevel 1 pause\r\n',encoding='ascii')
(TARGET/'ZATRZYMAJ.bat').write_text('@echo off\r\ncd /d "%~dp0"\r\n"%~dp0python\\python.exe" -E -s -B "%~dp0portable_launcher.py" --stop\r\npause\r\n',encoding='ascii')
(app/'.python-path').write_text(r'..\python\python.exe',encoding='ascii')
notice='''TSI-math-validator-5 Portable — Windows x64 — 2026-10-16

PL: Rozpakuj CAŁY katalog do folderu z prawem zapisu. Uruchom START.bat.
Nie trzeba instalować Pythona ani pobierać modeli. Pozostaw okno uruchomienia
otwarte. Zamknij Ctrl+C albo ZATRZYMAJ.bat. Serwer działa tylko lokalnie.
Port jest wybierany automatycznie od 8797, aby nie kolidować z instalacją 8795.
Przełącznik PL/EN zmienia interfejs; opisy zadań i polecenia nadal po polsku.
Kod źródłowy: app/code, app/dashboard, app/dashboard_server.py.
Modele i biblioteki są dołączone. Dane wykonania trafiają do app/runtime.
Wybór języka jest przechowywany przez przeglądarkę. Zmieniaj i przenoś cały
folder, nie sam plik EXE. Źródłowe skrypty historycznych eksperymentów
pozostają do wglądu; nie wszystkie są samodzielnymi poleceniami portable.
Nie dołączono historii .git, prywatnych dzienników runtime ani środowisk
deweloperskich. Wszelki kod aplikacji i pliki modeli z instalacji są w app.

EN: Extract the ENTIRE folder to a writable location. Run START.bat.
No Python installation or model download is required. Keep the launcher
window open. Stop with Ctrl+C or ZATRZYMAJ.bat. Loopback-only server.
The launcher selects a free port starting at 8797. PL/EN changes the UI;
instructions and word problems must still be in Polish. Complete source is
under app/code and app/dashboard. Models and dependencies are included.
Move the entire folder. Runtime data is written to app/runtime. Historical
experiment sources are included for reference, not all are portable commands.

Third-party licences: python/LICENSE.txt, python/Lib/site-packages/*dist-info,
app/code/manager/polish_encoder_safe/ATTRIBUTION.txt and ORIGINAL_MODEL_CARD.md.
This is a local private package, not a GitHub source publication.
'''
(TARGET/'CZYTAJ_README.txt').write_text(notice,encoding='utf-8-sig')
protected=json.loads((app/'code/manager/artifacts/protected_sources.json').read_text())
for name,digest in protected.items():assert hashlib.sha256((app/name).read_bytes()).hexdigest()==digest,name
active=json.loads((app/'code/manager/active_manager.json').read_text());assert hashlib.sha256((app/active['checkpoint']).read_bytes()).hexdigest()==active['sha256']
files=[p for p in TARGET.rglob('*') if p.is_file()]
(TARGET/'PACKAGE_INFO.json').write_text(json.dumps({'name':TARGET.name,'platform':'Windows x64','date':'2026-10-16','full_application_source':True,'models_included':True,'python_version':'3.12','protected_unchanged':len(protected),'files':len(files),'bytes':sum(p.stat().st_size for p in files)},indent=2),encoding='utf-8')
print('Portable folder ready: '+str(TARGET),flush=True)
