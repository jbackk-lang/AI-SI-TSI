import runpy,sys
from pathlib import Path
for arm in ['control','adapt_context']:
 sys.argv=['train_frozen_lexical_context_arm.py',arm]
 runpy.run_path(str(Path(__file__).with_name('train_frozen_lexical_context_arm.py')),run_name='__main__')
