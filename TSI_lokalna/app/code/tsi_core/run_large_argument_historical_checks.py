from pathlib import Path
import subprocess,sys
for script in ['validate_large_argument_historical_fresh.py','validate_large_argument_historical_retention.py']:
 subprocess.run([sys.executable,str(Path(__file__).parent/script)],check=True)
