"""Continue the accepted factual reader; contrast complete and shortened hours."""
from pathlib import Path
W=Path(__file__).resolve().parent
source=(W/'train_fact_binding.py').read_text(encoding='utf-8')
changes={
 "R=W/'fact-binding-20261023-v3'":"R=W/'complete-values-20261023-v1'",
 "cp=torch.load(parent/'candidate.pt',weights_only=True,map_location='cpu')":"cp=torch.load(W/'fact-binding-20261023-v3/candidate.pt',weights_only=True,map_location='cpu')",
 "f'Spotkanie jest o {7+(hour-6)%15}.'":"f'Spotkanie jest o {hour-10 if hour>=17 else hour+10 if hour<=11 else 7+(hour-6)%15}.'",
 "chosen=rng.sample(rows,4);model.train()":"chosen=rng.sample(rows,2)+rng.sample([r for r in rows if r['kind']=='time' and r['value'] in ('9','19')],2);model.train()",
 "parent='native-language-semantic-20261023',automatic_deployment":"parent='fact-binding-20261023-v3',automatic_deployment",
}
for old,new in changes.items():
 if old not in source:raise RuntimeError('Source changed: '+old)
 source=source.replace(old,new)
exec(compile(source,str(W/'train_fact_binding.py'),'exec'),{'__file__':str(W/'train_fact_binding.py'),'__name__':'__main__'})
