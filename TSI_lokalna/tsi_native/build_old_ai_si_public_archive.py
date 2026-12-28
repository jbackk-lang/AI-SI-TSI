"""Package only legacy source and base models; current TSI and private data excluded."""
import hashlib,json,os,re,shutil,time,zipfile
from pathlib import Path
from archive_split_io import SplitWriter

W=Path(__file__).resolve().parent
SOURCE=Path('C:/Users/jback/Downloads/a/AI-SI-TSI/archiwum/AI-SI_2026-10-18').resolve()
OUT=W/'old-ai-si-public-archive-20261027';OUT.mkdir(exist_ok=True)
SKIP={'.git','.venv','venv','node_modules','__pycache__','.cache','artifacts','data','runtime','models',
    'local_snapshots','logs','history','sessions','conversations','memory','notes','cache','archive','archiwum',
    'docs','documentation_history','launcher_history','dokumentacja-github'}
CODE_EXT={'.py','.js','.ts','.css','.html','.bat','.ps1','.toml','.yml','.yaml','.ini','.cfg','.txt','.md','.rst','.json'}
SECRET=re.compile(rb'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|sk-(?:proj-)?[A-Za-z0-9_-]{25,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY)')
saved=json.loads((OUT/'build-state.json').read_text(encoding='utf-8')) if (OUT/'build-state.json').exists() else {}
included=saved.get('included',[]);excluded=[];packages=saved.get('packages',[]);begin=time.monotonic()
def emit(value):
    with (OUT/'build-progress.log').open('a',encoding='utf-8') as f:f.write(json.dumps(value,ensure_ascii=False)+'\n')
    print(json.dumps(value,ensure_ascii=False),flush=True)
def safe_text(p):
    name=p.name.lower()
    if name.startswith('.env') or any(x in name for x in ('credential','password','secret','chat_history','preferences','conversation','historia','history')):return False
    if p.stat().st_size>8*1024**2:return False
    data=p.read_bytes()
    if SECRET.search(data):return False
    if re.search(rb'\b\d{26}\b',data):return False
    return True
def add_files(label,files,models=False):
    if any(p['name']==label for p in packages):
        emit(dict(phase='package_already_ready',package=label));return
    writer=SplitWriter(OUT/(label+'.zip'))
    entries=[]
    with zipfile.ZipFile(writer,'w',compression=zipfile.ZIP_STORED if models else zipfile.ZIP_DEFLATED,compresslevel=None if models else 1,allowZip64=True) as z:
        for p in files:
            rel=p.relative_to(SOURCE);archive_name='AI-SI_2026-10-18/'+rel.as_posix()
            stat=p.stat();digest=hashlib.sha256();copied=0;next_report=256*1024**2
            info=zipfile.ZipInfo(archive_name);info.compress_type=zipfile.ZIP_STORED if models else zipfile.ZIP_DEFLATED
            with p.open('rb') as src,z.open(info,'w',force_zip64=True) as dst:
                while True:
                    chunk=src.read(4*1024**2)
                    if not chunk:break
                    digest.update(chunk);dst.write(chunk);copied+=len(chunk)
                    if copied>=next_report:
                        emit(dict(phase='packing_file',package=label,bytes_done=copied,bytes_total=stat.st_size,seconds=round(time.monotonic()-begin,1)))
                        next_report+=256*1024**2
            if p.stat().st_size!=stat.st_size or p.stat().st_mtime_ns!=stat.st_mtime_ns:raise RuntimeError('Source changed during archive creation: '+str(rel))
            entry=dict(path=rel.as_posix(),bytes=stat.st_size,sha256=digest.hexdigest(),mtime_ns=stat.st_mtime_ns)
            entries.append(entry);included.append(entry)
            if stat.st_size>100*1024**2:emit(dict(phase='packed_large_file',package=label,path=rel.as_posix(),bytes=stat.st_size,seconds=round(time.monotonic()-begin,1)))
        z.writestr('ARCHIVE_CONTENTS.json',json.dumps(dict(package=label,files=entries),ensure_ascii=False,indent=2))
    writer.close()
    packages.append(dict(name=label,parts=writer.parts,files=len(entries),source_bytes=sum(x['bytes'] for x in entries)))
    (OUT/'build-state.json').write_text(json.dumps(dict(packages=packages,included=included),ensure_ascii=False,indent=2),encoding='utf-8')
    emit(dict(phase='package_ready',package=label,parts=len(writer.parts),source_bytes=sum(x['bytes'] for x in entries)))

code=[]
for folder,dirs,files in os.walk(SOURCE):
    dirs[:]=[d for d in dirs if d.lower() not in SKIP and not d.lower().startswith('tsi')]
    for name in files:
        p=Path(folder)/name;rel=p.relative_to(SOURCE)
        if p.suffix.lower() not in CODE_EXT and name.lower() not in ('license','notice'):continue
        if name.lower().startswith('tsi') or not safe_text(p):excluded.append(str(rel));continue
        if p.suffix.lower()=='.json' and name.lower() not in ('package.json','package-lock.json','tsconfig.json','config.json','manifest.json'):excluded.append(str(rel));continue
        if name.lower().startswith('readme'):
            data=p.read_text(encoding='utf-8',errors='replace')
            if re.search(r'(?i)[a-z]:[\\/]|/users/|/home/',data):excluded.append(str(rel));continue
        code.append(p)
add_files('AI-SI-legacy-code-2026-10-18',sorted(code))
for model in sorted((SOURCE/'SI/models').iterdir()):
    if not model.is_dir():continue
    files=[]
    for folder,dirs,names in os.walk(model):
        dirs[:]=[d for d in dirs if not d.startswith('.') and d!='__pycache__']
        for name in names:
            p=Path(folder)/name
            if name.startswith('.') or name in ('download_manifest.json',):continue
            if p.suffix.lower() in ('.gguf','.safetensors','.bin','.spm') or safe_text(p):files.append(p)
    add_files('AI-SI-base-'+model.name,sorted(files),models=True)

manifest=dict(archive_date='2026-10-27',legacy_source='AI-SI_2026-10-18',packages=packages,
    current_TSI_included=False,private_databases_included=False,conversation_history_included=False,
    excluded_categories=sorted(SKIP),excluded_code_files=excluded,
    total_source_bytes=sum(x['bytes'] for x in included),total_archive_bytes=sum(p['bytes'] for a in packages for p in a['parts']))
(OUT/'MANIFEST.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
(OUT/'local-cleanup-plan.json').write_text(json.dumps(dict(source_root=str(SOURCE),files=included),ensure_ascii=False,indent=2),encoding='utf-8')
(OUT/'SHA256SUMS.txt').write_text(''.join(p['sha256']+'  '+p['name']+'\n' for a in packages for p in a['parts']),encoding='utf-8')
shutil.copyfile(W/'archive_split_io.py',OUT/'archive_split_io.py')
(OUT/'RESTORE.py').write_text('''from pathlib import Path
import json,zipfile
from archive_split_io import SplitReader
root=Path(__file__).resolve().parent
manifest=json.loads((root/'MANIFEST.json').read_text(encoding='utf-8'))
dest=root/'AI-SI-restored'
dest.mkdir(exist_ok=False)
for package in manifest['packages']:
    parts=[root/p['name'] for p in package['parts']]
    with SplitReader(parts) as stream,zipfile.ZipFile(stream) as archive:
        for entry in archive.infolist():
            if entry.filename=='ARCHIVE_CONTENTS.json':continue
            target=(dest/entry.filename).resolve()
            if not target.is_relative_to(dest.resolve()):raise ValueError('Unsafe archive path')
            archive.extract(entry,dest)
print('Restored:',dest)
''',encoding='utf-8')
(OUT/'RESTORE.bat').write_text('@echo off\r\ncd /d "%~dp0"\r\npy -3 RESTORE.py\r\npause\r\n',encoding='ascii')
(OUT/'README.md').write_text('''# Stare AI-SI — archiwum z 18 października 2026

Paczki zawierają wybrane historyczne źródła oraz bazowe modele Bielik, Qwen, Whisper i OPUS. Obecny kod i wagi TSI, prywatne bazy, dokumenty, historia rozmów i środowiska wykonawcze nie są częścią publikacji. To archiwum historyczne, nie gotowa aplikacja portable.

Pobierz wszystkie części potrzebnych paczek, MANIFEST.json, archive_split_io.py i RESTORE.py do jednego katalogu. Do odtworzenia całego zestawu pobierz wszystkie części wszystkich paczek i uruchom RESTORE.bat (Python 3). Części .zip.001, .zip.002 itd. są fragmentami jednego archiwum ZIP; nie otwieraj każdej jako niezależnego ZIP-a. Zestaw można również scalić i otworzyć narzędziem obsługującym archiwa dzielone.

SHA256SUMS.txt zawiera sumy części. Archiwum nie obejmuje prywatnej pamięci ani danych użytkownika, więc nie odtwarza dawnego stanu rozmów. Zależności trzeba zainstalować osobno według zachowanych plików projektu. Nazwy paczek opisują modele zewnętrznych autorów, nie modele TSI.
''',encoding='utf-8')
emit(dict(phase='finished',packages=len(packages),source_GB=round(manifest['total_source_bytes']/1e9,3),archive_GB=round(manifest['total_archive_bytes']/1e9,3)))
