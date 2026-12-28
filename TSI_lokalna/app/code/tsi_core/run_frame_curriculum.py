import runpy,sys
from pathlib import Path
for arm in ['random_control','balanced_frames']:
 sys.argv=['train_frame_curriculum_arm.py',arm]
 runpy.run_path(str(Path(__file__).with_name('train_frame_curriculum_arm.py')),run_name='__main__')
