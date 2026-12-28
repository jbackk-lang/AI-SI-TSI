"""Publish explicit documentation files from clean remote checkouts only."""
from pathlib import Path
import subprocess,shutil,json,re
W=Path(__file__).resolve().parent;A=Path('C:/Users/jback/Downloads/a');PUB=W/'publish-readmes-20261023';PUB.mkdir(exist_ok=True)
results=[]
def git(folder,*args):
 result=subprocess.run(['git',*args],cwd=folder,capture_output=True,text=True,encoding='utf-8',errors='replace')
 if result.returncode:raise RuntimeError(result.stderr.strip() or result.stdout.strip())
 return result.stdout.strip()
for name in ('TSI-math-validator-5','TSI-MUZ'):
 source=A/name;target=PUB/name;url='https://github.com/jbackk-lang/'+name+'.git'
 if not (target/'.git').exists():git(PUB,'clone','--depth','1',url,str(target))
 files=['README.md','docs/INTEGRACJA_TSI_2026-10-23.md','docs/archiwum/README_przed_2026-10-23.md']
 if name=='TSI-math-validator-5':files+=['docs/dashboard-menu.png','docs/edytowalne-przyklady.png']
 for name_in_repo in files:
  origin=source/name_in_repo;dest=target/name_in_repo;dest.parent.mkdir(parents=True,exist_ok=True)
  if origin.suffix=='.md':
   text=origin.read_text(encoding='utf-8-sig')
   if re.search(r'(?i)(?:[A-Z]:[\\/]Users[\\/]|file://)',text):raise RuntimeError('Private local path detected in documentation')
   if name_in_repo.startswith('docs/archiwum/'):
    text=re.sub(r'\]\(docs/','](../',text)
    text=text.replace('](README_MUZ_ORIGINAL.md)','](../../README_MUZ_ORIGINAL.md)')
   dest.write_text(text,encoding='utf-8')
  else:shutil.copy2(origin,dest)
 git(target,'add','-f','--',*files)
 changed=git(target,'diff','--cached','--name-only').splitlines()
 if any(p not in files for p in changed):raise RuntimeError('Unexpected staged file')
 if changed:
  git(target,'commit','-m','docs: aktualny stan TSI, integracja i portable 2026-10-23')
  git(target,'push','origin','HEAD')
 sha=git(target,'rev-parse','HEAD');record=dict(repository=url.removesuffix('.git'),commit=sha,files=changed,code_or_weights_published=False);results.append(record)
 (W/'readme-push-results-20261023.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(record,ensure_ascii=False),flush=True)
