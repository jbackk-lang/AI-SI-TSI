"""Longer continuation of factual binding with the previous candidate retained."""
from pathlib import Path
W=Path(__file__).resolve().parent
source=(W/'train_relational_binding.py').read_text(encoding='utf-8')
assert 'relational-binding-20261023-v1' in source
source=source.replace('relational-binding-20261023-v1','relational-binding-20261023-v2')
source=source.replace("cp=torch.load(W/'complete-values-20261023-v1/candidate.pt'","cp=torch.load(W/'relational-binding-20261023-v1/candidate.pt'")
# Extend the same protocol, not the length of individual answers or input windows.
source=source.replace("exec(compile(source,", "source=source.replace('max_steps=400,max_seconds=600','max_steps=600,max_seconds=1800').replace('range(1,401)','range(1,601)').replace('>=600','>=1800')\nexec(compile(source,")
exec(compile(source,str(W/'train_relational_binding.py'),'exec'),{'__file__':str(W/'train_relational_binding.py'),'__name__':'__main__'})
