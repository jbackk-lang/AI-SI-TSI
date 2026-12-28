import importlib
import json
import time
from pathlib import Path
start=time.monotonic()
for name in ['torch','sympy','tokenizers','pypdf','pdfplumber','reportlab','PIL','scipy','matplotlib']:
    before=time.monotonic()
    print(json.dumps({'import_start':name,'elapsed':round(before-start,2)}),flush=True)
    module=importlib.import_module(name)
    print(json.dumps({'import_done':name,'seconds':round(time.monotonic()-before,2),'file':str(Path(module.__file__).resolve())}),flush=True)
