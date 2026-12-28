"""After publication, replace only the archive-status marker in documentation."""
import base64,json,os,re,subprocess
from pathlib import Path
import requests
W=Path(__file__).resolve().parent;OUT=W/'old-ai-si-public-archive-20261027'
proof=json.loads((OUT/'published.json').read_text(encoding='utf-8'))
assert proof['repository']=='jbackk-lang/AI-SI-TSI' and proof['draft'] is False
pattern=r'<!-- AI_SI_ARCHIVE_STATUS -->.*?<!-- /AI_SI_ARCHIVE_STATUS -->'
replacement='<!-- AI_SI_ARCHIVE_STATUS -->\n**Paczki są opublikowane.** Pobieranie: [archiwum starego AI-SI]('+proof['url']+').\n<!-- /AI_SI_ARCHIVE_STATUS -->'
env=dict(os.environ,GIT_TERMINAL_PROMPT='0',GCM_INTERACTIVE='never')
local=W/'publish-readmes-20261023/AI-SI-TSI'
r=subprocess.run(['git','credential','fill'],input='protocol=https\nhost=github.com\n\n',text=True,capture_output=True,env=env,cwd=local,timeout=30)
assert r.returncode==0,'GitHub credential unavailable'
c=dict(line.split('=',1) for line in r.stdout.splitlines() if '=' in line);token=c['password']
s=requests.Session();s.headers.update({'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json','User-Agent':'AI-SI-archive-docs'})
url='https://api.github.com/repos/jbackk-lang/AI-SI-TSI/contents/README.md'
response=s.get(url,timeout=30);response.raise_for_status();data=response.json()
text=base64.b64decode(data['content']).decode('utf-8')
changed=re.sub(pattern,replacement,text,flags=re.S)
if changed!=text:
    response=s.put(url,json=dict(message='docs: paczki archiwalne AI-SI sa opublikowane',sha=data['sha'],content=base64.b64encode(changed.encode()).decode()),timeout=30)
    response.raise_for_status()
for path in [Path('C:/Users/jback/Downloads/a/AI-SI-TSI/README.md')]:
    if path.exists():
        old=path.read_text(encoding='utf-8-sig');new=re.sub(pattern,replacement,old,flags=re.S)
        if new!=old:path.write_text(new,encoding='utf-8')
status=subprocess.run(['git','status','--porcelain'],cwd=local,capture_output=True,text=True,timeout=20)
if status.returncode==0 and not status.stdout.strip():
    subprocess.run(['git','pull','--ff-only','origin','main'],cwd=local,env=env,timeout=60,check=False)
(OUT/'readme-status-updated.json').write_text(json.dumps(dict(remote_updated=changed!=text,url=proof['url']),indent=2),encoding='utf-8')
print('Archive status updated in public and local README.')
