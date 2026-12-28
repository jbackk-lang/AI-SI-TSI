from pathlib import Path
import runpy
import sys
import webbrowser
from threading import Timer

root = Path(__file__).resolve().parent
runpy.run_path(str(root / 'bootstrap.py'))['relocate']()
sys.path.insert(0, str(root / 'tsi_general'))
if '--stop' in sys.argv:
    runpy.run_path(str(root / 'tsi_general/launcher.py'), run_name='__main__')
else:
    no_browser = '--no-browser' in sys.argv
    if no_browser:
        sys.argv.remove('--no-browser')
    else:
        Timer(1.0, lambda: webbrowser.open('http://127.0.0.1:8791/')).start()
    runpy.run_path(str(root / 'tsi_general/server.py'), run_name='__main__')
