"""Download the public CLARIN-PL QA corpus, never remote executable code."""
import hashlib,json,time,urllib.request
from pathlib import Path
W=Path(__file__).resolve().parent;R=W/'data/poquad-20261026';R.mkdir(exist_ok=True)
COMMIT='90070940f69f71327a437b9531ad3c90395f6edb'
BASE=f'https://huggingface.co/datasets/clarin-pl/poquad/resolve/{COMMIT}/'
records=[]
for name in ['README.md','poquad-train.json','poquad-dev.json']:
 target=R/name
 if not target.exists():
  temp=R/(name+'.part')
  with urllib.request.urlopen(BASE+name,timeout=60) as response,temp.open('wb') as stream:
   size=0
   while True:
    block=response.read(1024*1024)
    if not block:break
    stream.write(block);size+=len(block)
    if size%(8*1024*1024)==0:print(json.dumps(dict(file=name,downloaded_bytes=size)),flush=True)
  temp.replace(target)
 records.append(dict(file=name,url=BASE+name,bytes=target.stat().st_size,sha256=hashlib.sha256(target.read_bytes()).hexdigest()));print(json.dumps(records[-1]),flush=True)
manifest=dict(publisher='CLARIN-PL',dataset='PoQuAD',source='https://huggingface.co/datasets/clarin-pl/poquad',license_as_declared_by_publisher='CC-BY-4.0',revision=COMMIT,downloaded_files=records,remote_code_executed=False,user_files_uploaded=False)
(R/'SOURCE_MANIFEST.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
(R/'ATTRIBUTION.md').write_text('# PoQuAD\n\nSource: CLARIN-PL, https://huggingface.co/datasets/clarin-pl/poquad\n\nDataset card declares CC BY 4.0. Original files and their README are preserved unchanged. Wikipedia article titles, passages and original annotations remain in the downloaded source files. Derived training sets must retain this provenance.\n',encoding='utf-8')
