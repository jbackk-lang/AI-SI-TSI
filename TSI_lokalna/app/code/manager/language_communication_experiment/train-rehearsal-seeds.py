import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pathlib import Path
from language_rehearsal import run
for seed in [29,43]:run(seed,Path(__file__).resolve().parents[1]/f'rehearsal_experiment/seed{seed}')
