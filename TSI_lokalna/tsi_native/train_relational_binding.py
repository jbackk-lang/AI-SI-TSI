"""Joint ownership, revision and complete-number rehearsal; local research only."""
from pathlib import Path
W=Path(__file__).resolve().parent
source=(W/'train_fact_binding.py').read_text(encoding='utf-8')
augmentation='''
# The same source has two questions with different gold values.
for a,ga in names:
 for b,gb in names:
  if a==b:continue
  for ca in colors:
   for cb in colors:
    if ca==cb:continue
    for owner,gen,value,wrong in [(a,ga,ca,cb),(b,gb,cb,ca)]:
     rows.append(dict(prompt=f'{a} ma {ca} plecak. {b} ma {cb} plecak. Jaki kolor ma plecak {gen}?',answer=f'Plecak {gen} jest {value}.',wrong=f'Plecak {gen} jest {wrong}.',value=value,kind='color'))
for before in range(7,22):
 for after in range(7,22):
  if before==after:continue
  for text in [f'Najpierw ustalono spotkanie na {before}. Potem przełożono je na {after}.',f'Stara godzina spotkania to {before}, nowa godzina to {after}.']:
   rows.append(dict(prompt=text+' O której jest aktualnie spotkanie?',answer=f'Spotkanie jest o {after}.',wrong=f'Spotkanie jest o {before}.',value=str(after),kind='time'))
   rows.append(dict(prompt=text+' Która godzina była podana wcześniej?',answer=f'Poprzednia godzina to {before}.',wrong=f'Poprzednia godzina to {after}.',value=str(before),kind='time'))
# Penalize digit repetition as well as the wrong numeric value.
for hour in range(7,22):
 for name,gen in names:
  rows.append(dict(prompt=f'{name} ma czerwony plecak. Zebranie zacznie się o {hour}. Podaj godzinę zebrania.',answer=f'Zebranie zacznie się o {hour}.',wrong=f'Zebranie zacznie się o {str(hour)*3}.',value=str(hour),kind='time'))
# Prior transfer failures become development examples, never a blind claim.
transfer=json.loads((W/'binding-transfer-20261023/cases.json').read_text(encoding='utf-8'))
dev.extend(dict(prompt=r['prompt'],value=r['expected'],kind=r['kind']) for r in transfer)
'''
changes={
 "R=W/'fact-binding-20261023-v3'":"R=W/'relational-binding-20261023-v1'",
 "cp=torch.load(parent/'candidate.pt',weights_only=True,map_location='cpu')":"cp=torch.load(W/'complete-values-20261023-v1/candidate.pt',weights_only=True,map_location='cpu')",
 "parent='native-language-semantic-20261023',automatic_deployment":"parent='complete-values-20261023-v1',automatic_deployment",
 "(R/'curriculum.json').write_text":augmentation+"\n(R/'curriculum.json').write_text",
}
for old,new in changes.items():
 if old not in source:raise RuntimeError('Source changed: '+old)
 source=source.replace(old,new)
exec(compile(source,str(W/'train_fact_binding.py'),'exec'),{'__file__':str(W/'train_fact_binding.py'),'__name__':'__main__'})
