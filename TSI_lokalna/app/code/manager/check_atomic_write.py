import tempfile
from pathlib import Path
from unittest.mock import patch
import trial

with tempfile.TemporaryDirectory() as directory:
 path=Path(directory)/'status.json'
 real=trial.os.replace;calls=[]
 def retry(source,destination):
  calls.append(1)
  if len(calls)<3:raise PermissionError(5,'busy')
  return real(source,destination)
 with patch.object(trial.os,'replace',retry):trial.save_json(path,{'ok':True})
 assert trial.json.loads(path.read_text())=={'ok':True}
 assert len(calls)==3
 print('atomic replacement retry verified')
