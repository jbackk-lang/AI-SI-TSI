"""Publish the explicitly approved public legacy archive; never current TSI."""
import json,os,subprocess,time,urllib.parse
from pathlib import Path
import requests

W=Path(__file__).resolve().parent;OUT=W/'old-ai-si-public-archive-20261027'
REPO='jbackk-lang/AI-SI-TSI';TAG='archive-ai-si-2026-10-18'
manifest=json.loads((OUT/'MANIFEST.json').read_text(encoding='utf-8'))
assert manifest['current_TSI_included'] is False and manifest['private_databases_included'] is False
env=dict(os.environ,GIT_TERMINAL_PROMPT='0',GCM_INTERACTIVE='never')
proc=subprocess.run(['git','credential','fill'],input='protocol=https\nhost=github.com\n\n',text=True,capture_output=True,env=env,timeout=30,
    cwd=W/'publish-readmes-20261023/AI-SI-TSI')
if proc.returncode:raise SystemExit('GitHub login unavailable; no credential content printed')
credential=dict(line.split('=',1) for line in proc.stdout.splitlines() if '=' in line)
token=credential.get('password');assert token
session=requests.Session();session.headers.update({'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json',
    'X-GitHub-Api-Version':'2022-11-28','User-Agent':'AI-SI-legacy-archive-publisher'})
API='https://api.github.com/repos/'+REPO
def call(method,url,**kwargs):
    assert url.startswith(API+'/') or url.startswith('https://uploads.github.com/repos/'+REPO+'/')
    response=session.request(method,url,timeout=(30,1200),**kwargs)
    if response.status_code>=400:raise RuntimeError('GitHub HTTP '+str(response.status_code)+' '+response.text[:250])
    return response.json()

body='''# Archiwum starego AI-SI — stan z 18 października 2026

Wybrane historyczne źródła oraz bazowe modele zewnętrzne używane przez stare AI-SI: Bielik, Qwen, Whisper i OPUS.
**Nie zawiera obecnego kodu, wag ani pamięci TSI, prywatnych baz danych, dokumentów ani historii rozmów.**

To archiwum historyczne, nie gotowa aplikacja portable. Pobierz README.md, MANIFEST.json, RESTORE.py, RESTORE.bat,
archive_split_io.py oraz wszystkie części wybranych paczek. Pełne odtworzenie przez RESTORE.bat wymaga całego zestawu
i Pythona 3. Części .zip.001/.zip.002 są fragmentami jednego ZIP-a. SHA256SUMS.txt zawiera ich sumy.
Szczegóły pochodzenia i licencje modeli: MODEL-NOTICES.md oraz LICENSES.zip.
'''
existing=call('GET',API+'/releases?per_page=100')
release=next((r for r in existing if r['tag_name']==TAG),None)
if release is None:
    release=call('POST',API+'/releases',json=dict(tag_name=TAG,name='AI-SI — archiwum kodu i modeli 2026-10-18',body=body,draft=True,prerelease=True))
assert release['draft'],'Refusing to alter a previously public release'
files=[OUT/p['name'] for package in manifest['packages'] for p in package['parts']]
files += [OUT/name for name in ('README.md','MANIFEST.json','SHA256SUMS.txt','RESTORE.py','RESTORE.bat','archive_split_io.py','MODEL-NOTICES.md','LICENSES.zip')]
assert all(p.is_file() and p.stat().st_size<1024**3 for p in files)

class ProgressFile:
    def __init__(self,path):self.path=path;self.file=path.open('rb');self.sent=0;self.mark=0
    def __len__(self):return self.path.stat().st_size
    def read(self,n=-1):
        data=self.file.read(n);self.sent+=len(data)
        if self.sent-self.mark>=32*1024**2:
            self.mark=self.sent
            (OUT/'upload-progress.json').write_text(json.dumps(dict(file=self.path.name,sent=self.sent,total=len(self))),encoding='utf-8')
        return data
    def close(self):self.file.close()

for path in files:
    release=call('GET',API+'/releases/'+str(release['id']))
    prior=next((a for a in release['assets'] if a['name']==path.name),None)
    if prior:
        assert prior['size']==path.stat().st_size and prior['state']=='uploaded'
        print('Already uploaded:',path.name,flush=True);continue
    stream=ProgressFile(path)
    try:
        asset=call('POST','https://uploads.github.com/repos/'+REPO+'/releases/'+str(release['id'])+'/assets?name='+urllib.parse.quote(path.name),
            data=stream,headers={'Content-Type':'application/octet-stream','Content-Length':str(len(stream))})
    finally:stream.close()
    assert asset['size']==path.stat().st_size and asset['state']=='uploaded'
    print('Uploaded:',path.name,asset['size'],flush=True)
release=call('PATCH',API+'/releases/'+str(release['id']),json=dict(draft=False,prerelease=True,body=body))
proof=dict(repository=REPO,url=release['html_url'],tag=TAG,draft=release['draft'],
    assets=[dict(name=a['name'],bytes=a['size'],state=a['state'],url=a['browser_download_url']) for a in release['assets']],
    redownload_skipped_at_user_request=True,restore_test_skipped_at_user_request=True)
(OUT/'published.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(proof,ensure_ascii=False),flush=True)
