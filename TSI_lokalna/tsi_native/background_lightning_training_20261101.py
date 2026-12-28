"""One bounded Lightning continuation, independent of browser/session lifetime."""
import os,sys,runpy
from pathlib import Path
root=Path(__file__).parent
out=(root/'lightning-training-20261101.stdout.log').open('a',encoding='utf-8',buffering=1)
err=(root/'lightning-training-20261101.stderr.log').open('a',encoding='utf-8',buffering=1)
sys.stdout=out;sys.stderr=err;os.dup2(out.fileno(),1);os.dup2(err.fileno(),2)
sys.argv=[str(root/'train_lightning_tsi_20261101.py'),'--steps','6']
runpy.run_path(sys.argv[0],run_name='__main__')
import gc
gc.collect()
# Continue the same Lightning checkpoint for two more updates. This exercises
# full optimizer/RNG restoration without restarting the curriculum.
sys.argv=[str(root/'train_lightning_tsi_20261101.py'),'--steps','8','--resume']
runpy.run_path(sys.argv[0],run_name='__main__')
