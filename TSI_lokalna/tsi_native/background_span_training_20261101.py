"""Independent hidden Windows entry, preserving the live training log."""
import os,sys,runpy
from pathlib import Path
root=Path(__file__).parent
out=(root/'context-span-training-20261101.stdout.log').open('a',encoding='utf-8',buffering=1)
err=(root/'context-span-training-20261101.stderr.log').open('a',encoding='utf-8',buffering=1)
sys.stdout=out;sys.stderr=err;os.dup2(out.fileno(),1);os.dup2(err.fileno(),2)
sys.argv=[str(root/'train_context_spans_20261101.py')]
runpy.run_path(sys.argv[0],run_name='__main__')
