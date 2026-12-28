"""Resume only our dated staging directories; independent physical copies."""
from pathlib import Path
W=Path(__file__).resolve().parent;script=(W/'build_connected_portables.py').read_text(encoding='utf-8')
start=script.index('def copy(root,target):');end=script.index('def total(root):',start)
copy_code='''def copy(root,target):
 from concurrent.futures import ThreadPoolExecutor,as_completed
 entries=list(selected(root));count=0;size=0;skipped=0
 def transfer(entry):
  source,relative=entry;path=target/relative;path.parent.mkdir(parents=True,exist_ok=True);a=source.stat()
  if path.exists():
   b=path.stat()
   if a.st_size==b.st_size and a.st_mtime_ns==b.st_mtime_ns:return a.st_size,True
  shutil.copy2(source,path);return a.st_size,False
 with ThreadPoolExecutor(max_workers=4) as pool:
  for future in as_completed([pool.submit(transfer,e) for e in entries]):
   length,was_skipped=future.result();count+=1;size+=length;skipped+=was_skipped
   if count%2000==0:print(json.dumps(dict(phase='copy',target=target.name,files=count,total=len(entries),MiB=round(size/1048576),already_copied=skipped)),flush=True)
 print(json.dumps(dict(phase='copied',target=target.name,files=count,bytes=size,already_copied=skipped)),flush=True)
 return size
'''
script=script[:start]+copy_code+script[end:]
script=script.replace("if target.exists():raise RuntimeError('Existing stage must not be overwritten: '+str(target))\n target.mkdir();", "if target.resolve().parent!=A or not target.name.endswith('-Portable-'+date):raise RuntimeError('Invalid staging path')\n target.mkdir(exist_ok=True);")
exec(compile(script,str(W/'build_connected_portables.py'),'exec'),{'__file__':str(W/'build_connected_portables.py'),'__name__':'__main__'})
