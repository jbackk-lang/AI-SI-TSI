from pathlib import Path
import tempfile,msvcrt,json
from learning_versions import ensure_history,record_version,request_rollback,apply_when_idle
root=Path(tempfile.mkdtemp(prefix='tsi-versions-',dir=Path(__file__).resolve().parent))
(root/'initial.pt').write_bytes(b'initial');ensure_history(root,{'a':'A'})
for i in (1,2):
    (root/'accepted.pt').write_bytes(str(i).encode());record_version(root,{'a':'A','b':str(i)},i)
lock=(root/'learning.lock').open('a+b');lock.write(b'0');lock.flush();lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
result=request_rollback(root,2);assert result['queued'];assert (root/'accepted.pt').read_bytes()==b'2'
lock.close();result=apply_when_idle(root)
assert result['active_version']==0 and (root/'accepted.pt').read_bytes()==b'initial'
assert json.loads((root/'memory.json').read_text())=={'a':'A'}
try:request_rollback(root,2)
except ValueError:pass
else:raise AssertionError('Must refuse insufficient history')
print('Queued during training; two-version rollback restores weights and matching memory; insufficient history refused.')
