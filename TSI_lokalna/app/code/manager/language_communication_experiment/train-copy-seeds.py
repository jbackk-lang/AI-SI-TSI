import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pathlib import Path
from slot_copy_language import train
for seed in [29,43]:train(seed,Path(__file__).resolve().parents[1]/f'slot_copy_experiment_v2/seed{seed}')
