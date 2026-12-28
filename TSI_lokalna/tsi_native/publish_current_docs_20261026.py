"""Explicit documentation-only local sync and Git publication."""
import hashlib,json,re,subprocess,sys
from pathlib import Path
W=Path(__file__).resolve().parent;P=W/'publish-readmes-20261023/AI-SI-TSI'
files=json.loads((W/'PUBLICATION_FILES_20261026.json').read_text(encoding='utf-8'))
assert set(files)=={'README.md','HISTORIA_TSI.md','CONTRIBUTORS.md','docs/archiwum/README_przed_integracja_2026-10-26.md','docs/STAN_TSI_2026-10-26.json'}
for filename in files:
    assert not re.search(r'(?i)(?:(?<![a-z0-9])[a-z]:[\\/]|file://|/Users/|/home/)',(P/filename).read_text(encoding='utf-8'))

def git(*args):
    result=subprocess.run(['git',*args],cwd=P,capture_output=True,text=True,encoding='utf-8',errors='replace')
    if result.returncode:raise RuntimeError(result.stderr.strip() or result.stdout.strip())
    return result.stdout.strip()

mode=sys.argv[1]
if mode=='local':
    roots=[Path('C:/Users/jback/Downloads/a/AI-SI-TSI'),Path('C:/Users/jback/Downloads/a/AI-SI-TSI-git')]
    for root in roots:
        assert root.is_dir()
        for name in ('README.md','HISTORIA_TSI.md'):
            origin=root/name
            if origin.exists():
                backup=root/'docs/archiwum'/(name.removesuffix('.md')+'_local_przed_2026-10-26.md')
                assert backup.resolve().is_relative_to(root.resolve())
                backup.parent.mkdir(exist_ok=True,parents=True)
                if not backup.exists():backup.write_bytes(origin.read_bytes())
        for filename in files:
            target=root/filename;assert target.resolve().is_relative_to(root.resolve())
            target.parent.mkdir(exist_ok=True,parents=True)
            target.write_bytes((P/filename).read_bytes())
            assert hashlib.sha256(target.read_bytes()).digest()==hashlib.sha256((P/filename).read_bytes()).digest()
    result=dict(local_documentation_copies_updated=2,old_local_readme_and_history_archived=True,code_or_weights_changed=False)
elif mode=='push':
    assert git('remote','get-url','origin')=='https://github.com/jbackk-lang/AI-SI-TSI.git'
    assert not git('diff','--cached','--name-only')
    assert git('rev-list','--left-right','--count','HEAD...origin/main').split()==['0','0']
    git('add','--',*files)
    staged=git('diff','--cached','--name-only').splitlines()
    assert set(staged)==set(files),(staged,files)
    git('commit','-m','docs: aktualny stan TSI, wspólny trening i uczestnicy 2026-10-26')
    git('push','origin','HEAD:main')
    sha=git('rev-parse','HEAD');remote=git('ls-remote','origin','refs/heads/main').split()[0]
    assert sha==remote
    result=dict(repository='https://github.com/jbackk-lang/AI-SI-TSI',commit=sha,remote_verified=True,files=staged,code_or_weights_published=False)
else:raise ValueError('Choose local or push')
(W/('DOCS_20261026_'+mode+'.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False),flush=True)
