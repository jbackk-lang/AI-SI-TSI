from pathlib import Path
import time,json,shutil,hashlib
R=Path(__file__).resolve().parent/'native-language-foundation-20261023';S=R/'snapshots';S.mkdir(exist_ok=True);history=[];last=None;start=time.monotonic()
while time.monotonic()-start<3600:
 p=R/'candidate.pt'
 if p.exists() and not (R/'candidate.tmp').exists():
  stamp=p.stat().st_mtime_ns
  if stamp!=last:
   target=S/('version-'+str(len(history)+1).zfill(4)+'.pt');shutil.copy2(p,target)
   history.append({'file':target.name,'mtime_ns':stamp,'sha256':hashlib.sha256(target.read_bytes()).hexdigest()});last=stamp
   (S/'versions.json').write_text(json.dumps(history,indent=2),encoding='utf-8');print(json.dumps({'saved':target.name}),flush=True)
 if (R/'report.json').exists():break
 time.sleep(10)
