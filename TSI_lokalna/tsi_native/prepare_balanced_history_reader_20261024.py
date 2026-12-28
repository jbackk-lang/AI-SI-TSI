"""Restore the original numeric-role class balance in the continuation."""
from pathlib import Path
W=Path(__file__).resolve().parent
code=(W/'train_history_reader_continuation_20261024.py').read_text(encoding='utf-8')
code=code.replace("history-dependent-1/reader-training-v2'","history-dependent-1/reader-training-v3'")
code=code.replace("history-dependent-1/reader-training/checking.pt'","history-dependent-1/reader-training-v2/checking.pt'")
old="F.cross_entropy(b.flatten(0,1),tags.flatten())"
assert old in code
code=code.replace(old,"F.cross_entropy(b.flatten(0,1),tags.flatten(),weight=torch.tensor([.2,2.,2.,2.,2.]))")
code=code.replace('lr=.00015','lr=.0001')
code=code.replace("(R/'protocol.json').write_text", "protocol['numeric_role_weights']=[.2,2.,2.,2.,2.]\nprotocol['warm_start']='reader-training-v2/checking.pt'\n(R/'protocol.json').write_text")
target=W/'train_balanced_history_reader_20261024.py';assert not target.exists()
target.write_text(code,encoding='utf-8')
print('Prepared continuation with the original numeric-role class balance and full replay.')
