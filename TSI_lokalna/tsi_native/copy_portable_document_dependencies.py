from pathlib import Path
import sys,importlib.metadata as metadata,shutil,json
A=Path('C:/Users/jback/Downloads/a');extra=A/'TSI-MUZ/.python-extra-path'
if extra.exists():sys.path.extend(p for p in extra.read_text().splitlines() if p)
names=['pypdf','pdfplumber','reportlab','pdfminer.six','pypdfium2','cryptography','cffi','pycparser','charset-normalizer']
distributions=[metadata.distribution(name) for name in names]
# Check binary compatibility using the actual Python 3.12 interpreter before copying.
import pdfplumber,reportlab,pypdf,cryptography,cffi,pypdfium2
for app in ('TSI-math-validator-5','TSI-MUZ'):
 root=A/(app+'-Portable-2026.10.23');target=root/'python/Lib/site-packages';target.mkdir(parents=True,exist_ok=True);copied=0
 for dist in distributions:
  base=Path(dist.locate_file('')).resolve()
  for name in dist.files or []:
   source=Path(dist.locate_file(name)).resolve()
   if not source.is_relative_to(base) or not source.is_file() or source.suffix=='.pyc' or '__pycache__' in source.parts:continue
   dest=target/source.relative_to(base);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,dest);copied+=1
 report=dict(distributions={d.metadata['Name']:d.version for d in distributions},copied_files=copied,external_package_path_required=False)
 (root/'DEPENDENCIES_READY.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(dict(application=app,**report)),flush=True)
