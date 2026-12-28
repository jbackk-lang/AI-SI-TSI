from pathlib import Path
import subprocess,json,re
W=Path(__file__).resolve().parent;P=W/'publish-readmes-20261023/AI-SI-TSI'
files=json.loads((W/'tsi-assessment-publication-files.json').read_text(encoding='utf-8'))
def git(*args):
    r=subprocess.run(['git',*args],cwd=P,capture_output=True,text=True,encoding='utf-8',errors='replace')
    if r.returncode:raise RuntimeError(r.stderr.strip() or r.stdout.strip())
    return r.stdout.strip()
assert git('remote','get-url','origin')=='https://github.com/jbackk-lang/AI-SI-TSI.git'
assert len(files)==5 and set(files)=={'README.md','HISTORIA_TSI.md','docs/OCENA_TSI_2026-10-23.md','docs/POMIAR_TSI_2026-10-23.json','docs/archiwum/README_przed_ocena_2026-10-23.md'}
assert not git('diff','--cached','--name-only')
for name in files:
    text=(P/name).read_text(encoding='utf-8')
    assert not re.search(r'(?i)(?:(?<![a-z0-9])[a-z]:[\\/]|file://|/Users/|/home/)',text)
git('add','-f','--',*files)
changed=git('diff','--cached','--name-only').splitlines()
assert set(changed)==set(files),changed
print(json.dumps({'documentation_to_publish':changed},ensure_ascii=False),flush=True)
git('commit','-m','docs: aktualna ocena TSI i archiwum prac 2026-10-23')
git('push','origin','HEAD:main')
sha=git('rev-parse','HEAD')
remote=git('ls-remote','origin','refs/heads/main').split()[0]
assert sha==remote,'Remote commit differs from publication'
result={'repository':'https://github.com/jbackk-lang/AI-SI-TSI','commit':sha,'remote_verified':True,'files':changed,'code_or_weights_published':False}
(W/'tsi-assessment-push-20261023.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
