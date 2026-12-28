"""Restore only the user-requested base Qwen teacher from their GitHub release."""
import hashlib,json,shutil,time,zipfile
from pathlib import Path
import requests
from archive_split_io import SplitReader

W=Path(__file__).resolve().parent
SOURCE=W/'old-ai-si-public-archive-20261027'
ROOT=W/'teachers/qwen3-4b-instruct-2507';ROOT.mkdir(parents=True,exist_ok=True)
DOWNLOADS=ROOT/'downloads';DOWNLOADS.mkdir(exist_ok=True)
MANIFEST=json.loads((SOURCE/'MANIFEST.json').read_text(encoding='utf-8'))
PUBLISHED=json.loads((SOURCE/'published.json').read_text(encoding='utf-8'))
NAME='AI-SI-base-Qwen3-4B-Instruct-2507-GGUF'
PACKAGE=next(p for p in MANIFEST['packages'] if p['name']==NAME)
ASSETS={a['name']:a for a in PUBLISHED['assets']}
STATUS=ROOT/'restore-status.json'

def status(**value):
    value.update(model='Qwen3-4B-Instruct-2507-Q4_K_M',bielik_included=False,
                 current_tsi_weights_changed=False)
    STATUS.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(value,ensure_ascii=False),flush=True)

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(8*1024**2),b''):h.update(chunk)
    return h.hexdigest()

session=requests.Session();session.headers['User-Agent']='TSI-Qwen-teacher-restore'
parts=[]
for part in PACKAGE['parts']:
    name=part['name'];target=DOWNLOADS/name
    if target.exists():
        if target.stat().st_size!=part['bytes'] or digest(target)!=part['sha256']:
            raise RuntimeError('Existing completed archive part failed verification: '+name)
        parts.append(target);status(phase='verified_existing_part',part=name);continue
    partial=target.with_name(name+'.partial')
    url=ASSETS[name]['url']
    assert url.startswith('https://github.com/jbackk-lang/AI-SI-TSI/releases/download/archive-ai-si-2026-10-18/')
    for attempt in range(4):
        try:
            offset=partial.stat().st_size if partial.exists() else 0
            if offset==part['bytes']:break
            headers={'Range':f'bytes={offset}-'} if offset else {}
            with session.get(url,headers=headers,stream=True,timeout=(30,90)) as response:
                response.raise_for_status()
                if offset and response.status_code!=206:offset=0
                if response.status_code==206 and not response.headers.get('Content-Range','').startswith(f'bytes {offset}-'):
                    raise RuntimeError('Unexpected resume offset')
                mark=offset
                with partial.open('ab' if offset else 'wb') as stream:
                    status(phase='downloading',part=name,bytes_done=offset,bytes_total=part['bytes'])
                    for chunk in response.iter_content(4*1024**2):
                        if not chunk:continue
                        stream.write(chunk);offset+=len(chunk)
                        if offset>part['bytes']:raise RuntimeError('Download exceeds manifest size')
                        if offset-mark>=64*1024**2:
                            status(phase='downloading',part=name,bytes_done=offset,bytes_total=part['bytes']);mark=offset
            break
        except (requests.RequestException,OSError) as error:
            status(phase='retry',part=name,attempt=attempt+1,error=type(error).__name__)
            if attempt==3:raise
            time.sleep(2)
    if partial.stat().st_size!=part['bytes'] or digest(partial)!=part['sha256']:
        raise RuntimeError('Downloaded part failed size or SHA256 verification: '+name)
    partial.replace(target);parts.append(target);status(phase='part_verified',part=name)

with SplitReader(parts) as reader,zipfile.ZipFile(reader) as archive:
    files=[info for info in archive.infolist() if info.filename.endswith('.gguf')]
    assert len(files)==1 and Path(files[0].filename).name=='Qwen3-4B-Instruct-2507-Q4_K_M.gguf'
    info=files[0];target=ROOT/Path(info.filename).name
    if target.exists():
        if target.stat().st_size!=info.file_size:raise RuntimeError('Existing teacher model has a different size')
    else:
        status(phase='extracting_model',bytes_total=info.file_size)
        partial=target.with_suffix('.gguf.partial')
        with archive.open(info) as src,partial.open('wb') as dst:shutil.copyfileobj(src,dst,8*1024**2)
        if partial.stat().st_size!=info.file_size:raise RuntimeError('Incomplete model extraction')
        partial.replace(target)
status(phase='ready',model_path=str(target),model_bytes=target.stat().st_size,
       model_sha256=digest(target),release=PUBLISHED['url'])
