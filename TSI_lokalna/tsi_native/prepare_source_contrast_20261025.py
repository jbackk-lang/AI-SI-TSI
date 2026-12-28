from pathlib import Path
W=Path(__file__).resolve().parent
script=(W/'run_capacity_probe_20261025.py').read_text(encoding='utf-8')
script=script.replace("R=W/'capacity-probe-20261025-v1'","R=W/'source-contrast-20261025-v1'")
start=script.index('train=[];held=[]');end=script.index('protocol=dict(',start)
data='''from meaning_network import MeaningNetwork
network=MeaningNetwork(Path('C:/Users/jback/Downloads/a/AI-SI-TSI/TSI'))
branches=network.lookup('zamek')
building=next(r for r in branches if any('budynek warowny' in g for g in r['glosses']))
mechanism=next(r for r in branches if any('mechanizm zamykający' in g for g in r['glosses']))
meaning_a='Zamek to budowla.';meaning_b='Zamek to mechanizm.';question='Co oznacza zamek?';clarify='Doprecyzuj znaczenie.'
train=[form([meaning_a],question,'Budowla.'),form([meaning_b],question,'Mechanizm.'),form([],question,clarify),form([meaning_a,meaning_b],question,clarify)]
for row,kind in zip(train,['selected_building','selected_mechanism','missing_source','ambiguous_source']):row['kind']=kind
held=[form(['W tym opisie zamek to budowla.'],question,'Budowla.'),form(['W tym opisie zamek to mechanizm.'],question,'Mechanizm.'),form(['Glip to budowla.'],'Co oznacza glip?','Budowla.'),form(['Glip to mechanizm.'],'Co oznacza glip?','Mechanizm.'),form([meaning_a],'Czym jest zamek w podanym znaczeniu?','Budowla.'),form([meaning_b],'Czym jest zamek w podanym znaczeniu?','Mechanizm.'),form([],'Czym jest zamek w podanym znaczeniu?',clarify),form([meaning_b,meaning_a],question,clarify)]
previous=json.loads((W/'fact-binding-20261025-v1/data.json').read_text(encoding='utf-8'));protected=previous['protected'];monitor=train
(R/'meaning-provenance.json').write_text(json.dumps([dict(word=r['word'],sense_id=r['id'],glosses=r['glosses'],source=r['source']) for r in (building,mechanism)],ensure_ascii=False,indent=2),encoding='utf-8')
'''
script=script[:start]+data+script[end:]
script=script.replace("objective='Diagnostic four-example fit with no old-answer protection; no capacity expansion and no deployment'","objective='Same question, different source: two senses, missing source and ambiguity; balanced joint fitting and independent paraphrase/novel-word evaluation'")
script=script.replace('max_seconds=300,max_steps=32','max_seconds=420,max_steps=32')
script=script.replace('time.monotonic()-started>300','time.monotonic()-started>420')
script=script.replace('max_new_tokens=12','max_new_tokens=24')
script=script.replace('after=generate(train);transfer=generate(held)','after=generate(train);transfer=generate(held);retained=sum(exact(protected))\ncp={**base,\'encoder_checkpoint\':{**base[\'encoder_checkpoint\'],\'weights\':{k:v.detach().cpu().clone() for k,v in source.state_dict().items()}},\'generator_weights\':{k:v.detach().cpu().clone() for k,v in decoder.state_dict().items()},\'parent_checkpoint_sha256\':parent[\'sha256\']}\ntorch.save(cp,R/\'candidate.pt\')')
script=script.replace('transfer_total=4','transfer_total=len(held),protected_exact=retained,protected_total=len(protected),checkpoint=\'candidate.pt\'')
(W/'train_source_contrast_20261025.py').write_text(script,encoding='utf-8')
print('Prepared four balanced cases with identical questions; answer-only guessing cannot satisfy both source meanings.')
