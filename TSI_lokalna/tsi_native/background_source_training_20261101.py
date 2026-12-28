"""Hidden Windows background entry point with durable logs."""
import os,runpy,sys
from pathlib import Path
root=Path(__file__).parent
out=(root/'source-controller-20261101.stdout.log').open('a',encoding='utf-8',buffering=1)
err=(root/'source-controller-20261101.stderr.log').open('a',encoding='utf-8',buffering=1)
sys.stdout=out;sys.stderr=err
os.dup2(out.fileno(),1);os.dup2(err.fileno(),2)
sys.argv=[str(root/'continue_source_training_20261101.py'),'--resume-boundary']
runpy.run_path(sys.argv[0],run_name='__main__')
