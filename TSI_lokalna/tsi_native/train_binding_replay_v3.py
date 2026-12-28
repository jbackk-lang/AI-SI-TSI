from pathlib import Path
W=Path(__file__).resolve().parent
source=(W/'train_relational_binding.py').read_text(encoding='utf-8')
source=source.replace('relational-binding-20261023-v1','relational-binding-20261023-v3')
source=source.replace("cp=torch.load(W/'complete-values-20261023-v1/candidate.pt'","cp=torch.load(W/'relational-binding-20261023-v2/candidate.pt'")
extra="""
training_anchors=[{'prompt':r['prompt'],'answer':r['expected']} for r in json.loads((W/'open-dialogue-2026-10-21/generalization-2026-10-22-v1/report.json').read_text(encoding='utf-8'))['final_outputs'] if r['error']==0]
hard_rows=[r for r in rows if 'Jaki kolor ma plecak' in r['prompt'] or 'Która godzina była podana wcześniej' in r['prompt'] or 'O której jest aktualnie spotkanie' in r['prompt']]
"""
injection="source=source.replace(\"save(0);start=time.monotonic();history=[]\", "+repr(extra+"\nsave(0);start=time.monotonic();history=[]")+")\n"
injection+="source=source.replace('chosen=rng.sample(rows,4);model.train()','chosen=rng.sample(rows,2)+rng.sample(hard_rows,2);model.train()').replace('rng.choices(anchors,k=4)','rng.choices(training_anchors,k=4)').replace('lr=.0001','lr=.00003').replace('max_steps=400,max_seconds=600','max_steps=600,max_seconds=1800').replace('range(1,401)','range(1,601)').replace('>=600','>=1800')\n"
source=source.replace('exec(compile(source,',injection+'exec(compile(source,')
exec(compile(source,str(W/'train_relational_binding.py'),'exec'),{'__file__':str(W/'train_relational_binding.py'),'__name__':'__main__'})
