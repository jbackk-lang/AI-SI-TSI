"""One dialogue trial after the in-progress Polish data download, no schedule."""
import hashlib,json,os,runpy,sys,time
from pathlib import Path
root=Path(__file__).parent
out=(root/'dialogue-training-20261101.stdout.log').open('a',encoding='utf-8',buffering=1)
err=(root/'dialogue-training-20261101.stderr.log').open('a',encoding='utf-8',buffering=1)
sys.stdout=out;sys.stderr=err;os.dup2(out.fileno(),1);os.dup2(err.fileno(),2)
marker=root/'dialogue_data/aya/source.json';deadline=time.monotonic()+1200
while not marker.exists():
 if time.monotonic()>deadline:raise RuntimeError('Polish download did not finish within 20 minutes')
 time.sleep(5)
metadata=json.loads(marker.read_text(encoding='utf-8'))
if hashlib.sha256((marker.parent/'polish-pairs.json').read_bytes()).hexdigest()!=metadata['sha256']:
 raise RuntimeError('Polish source digest mismatch')
runpy.run_path(str(root/'prepare_dialogue_curriculum_20261101.py'),run_name='__main__')
sys.argv=[str(root/'train_dialogue_lightning_20261101.py')]
runpy.run_path(sys.argv[0],run_name='__main__')
