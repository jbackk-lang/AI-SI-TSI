from pathlib import Path
import hashlib,json,zipfile
W=Path(__file__).resolve().parent;B=W/'demo-release-20261024';D=B/'TSI-Math-Demo'
files=[]
for p in D.rglob('*'):
 if not p.is_file():continue
 rel=p.relative_to(D)
 if any(part in ('runtime','__pycache__','.git') for part in rel.parts):continue
 assert p.suffix.lower() not in ('.pt','.pth','.safetensors','.ckpt','.sqlite','.db','.pdf','.doc','.docx'),str(rel)
 assert not any(word in str(rel).lower() for word in ('tsi_shared','tsi_universal','artifacts','ai-access','training')),(str(rel))
 if rel.parts[0]=='app' and p.suffix=='.py':raise AssertionError('Application source in demo: '+str(rel))
 if rel.parts[0]=='app' and p.suffix in ('.html','.js','.css','.json'):
  s=p.read_text(encoding='utf-8');assert not __import__('re').search(r'C:[/\\]+Users[/\\]+jback',s,__import__('re').I),str(rel)
 files.append(p)
manifest={'edition':'DEMO','date':'2026-10-24','neural_tsi_included':False,'model_weights_included':False,'files':len(files),'unpacked_bytes':sum(p.stat().st_size for p in files),'runtime':'Python 3.12.10, SymPy 1.14.0, mpmath 1.3.0','checks':'8 standalone mathematical checks passed; no torch or tsi_shared installed'}
(D/'MANIFEST.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8');files.append(D/'MANIFEST.json')
out=B/'TSI-Math-Validator-DEMO-Windows-x64-2026-10-24.zip'
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for p in sorted(files):z.write(p,str(Path(D.name)/p.relative_to(D)))
digest=hashlib.sha256(out.read_bytes()).hexdigest();(B/'SHA256SUMS.txt').write_text(digest+'  '+out.name+'\n',encoding='ascii')
print(json.dumps({'zip':str(out),'bytes':out.stat().st_size,'sha256':digest,'unpacked_MB':round(manifest['unpacked_bytes']/1e6,2)},indent=2))
