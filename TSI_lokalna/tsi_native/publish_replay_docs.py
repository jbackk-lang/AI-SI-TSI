"""Synchronize and publish an explicit four-file documentation whitelist."""
from pathlib import Path
import json,sys,subprocess,re,hashlib
W=Path(__file__).resolve().parent;P=W/'publish-readmes-20261023/AI-SI-TSI'
files=json.loads((W/'replay-publication-files.json').read_text(encoding='utf-8'))
assert set(files)=={'README.md','HISTORIA_TSI.md','docs/POWTORKI_TSI_2026-10-23.md','docs/POWTORKI_TSI_2026-10-23.json','docs/POMIAR_TSI_2026-10-23.json','docs/OCENA_TSI_2026-10-23.md'}
for name in files:
    assert not re.search(r'(?i)(?:(?<![a-z0-9])[a-z]:[\\/]|file://|/Users/|/home/)',(P/name).read_text(encoding='utf-8'))
mode=sys.argv[1]
if mode=='local':
    section=(W/'replay-history-section.md').read_text(encoding='utf-8')
    marker='## 23 października 2026 — większy model i pięć etapów powtórek'
    roots=[Path('C:/Users/jback/Downloads/a/AI-SI-TSI'),Path('C:/Users/jback/Downloads/a/AI-SI-TSI-git')]
    for root in roots:
        assert root.resolve()==root
        backup=root/'docs/archiwum/README_przed_powiekszeniem_modelu_2026-10-23.md'
        backup.parent.mkdir(parents=True,exist_ok=True)
        if not backup.exists(): backup.write_bytes((root/'README.md').read_bytes())
        for name in files:
            target=root/name
            if name=='HISTORIA_TSI.md':
                text=target.read_text(encoding='utf-8-sig') if target.exists() else '# Historia TSI\n'
                if marker not in text: target.write_text(text.rstrip()+section+'\n',encoding='utf-8')
            else:
                target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((P/name).read_bytes())
        assert (root/'README.md').read_bytes()==(P/'README.md').read_bytes()
    result=dict(local_readme_copies_updated=2,previous_history_preserved=True,code_or_weights_changed=False)
elif mode=='push':
    def git(*args):
        r=subprocess.run(['git',*args],cwd=P,capture_output=True,text=True,encoding='utf-8',errors='replace')
        if r.returncode:raise RuntimeError(r.stderr.strip() or r.stdout.strip())
        return r.stdout.strip()
    assert git('remote','get-url','origin')=='https://github.com/jbackk-lang/AI-SI-TSI.git'
    assert not git('diff','--cached','--name-only')
    git('add','--',*files)
    assert set(git('diff','--cached','--name-only').splitlines())==set(files)
    git('commit','-m','docs: rozmiar TSI i wyniki pieciu etapow powtorek')
    git('push','origin','HEAD:main')
    sha=git('rev-parse','HEAD');assert sha==git('ls-remote','origin','refs/heads/main').split()[0]
    result=dict(repository='https://github.com/jbackk-lang/AI-SI-TSI',commit=sha,remote_verified=True,files=files,code_or_weights_published=False)
else:raise ValueError('Choose local or push')
(W/f'replay-docs-{mode}.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
