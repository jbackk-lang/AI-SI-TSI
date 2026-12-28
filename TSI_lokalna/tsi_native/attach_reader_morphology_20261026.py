"""Attach existing read-only morphology to the learned alignment input.

No neural weight update and no per-name entries are added. All comparisons use
the existing evaluation data; results are not an independent new benchmark.
"""
import hashlib,json,torch
from pathlib import Path
from try_neural_source_reader import load
from neural_span_reader import read_source
W=Path(__file__).resolve().parent;P=W/'neural-span-reader-20261026-v4';R=W/'neural-span-reader-20261026-v5'
R.mkdir(exist_ok=True);assert not (R/'result.json').exists()
torch.set_num_threads(2);cp=torch.load(P/'candidate.pt',map_location='cpu',weights_only=True)
original={k:v.clone() for k,v in cp['weights'].items()}
lexicon=W/'data/entry_lexicon/forms.sqlite';cp.update(lemma_features=True,lexicon_relative_path='data/entry_lexicon/forms.sqlite',lexicon_sha256=hashlib.sha256(lexicon.read_bytes()).hexdigest())
torch.save(cp,R/'candidate.pt');model,tok=load(R/'candidate.pt');assert all(torch.equal(v,model.state_dict()[k]) for k,v in original.items())
data=json.loads((P/'data.json').read_text(encoding='utf-8'));(R/'data.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
results={}
for split in ['dev','held']:
 out=[]
 for row in data[split]:
  reply=read_source(model,tok,row['context'],row['question']);correct=reply['status']=='unknown' if row['missing'] else reply['status']=='answered' and reply['source_span']==row['answer_span']
  out.append({**row,**reply,'expected_answer':row['answer'],'correct':correct})
 summary=dict(correct=sum(r['correct'] for r in out),total=len(out),known_correct=sum(r['correct'] for r in out if not r['missing']),known_total=sum(not r['missing'] for r in out),unknown_correct=sum(r['correct'] for r in out if r['missing']),unknown_total=sum(r['missing'] for r in out))
 results[split]=summary;(R/(split+'.json')).write_text(json.dumps(dict(summary=summary,outputs=out),ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(dict(split=split,**summary)),flush=True)
prior=json.loads((P/'result.json').read_text(encoding='utf-8'))
result=dict(neural_weights_changed=False,morphology_input_enabled=True,lemma_entries_manually_added=False,lexicon_relative_path=cp['lexicon_relative_path'],lexicon_sha256=cp['lexicon_sha256'],dev=results['dev'],held=results['held'],protected_correct_inherited_from_identical_backbone=prior['protected_correct'],protected_total=prior['protected_total'],protected_generation_not_repeated=True,production_changed=False,checkpoint_sha256=hashlib.sha256((R/'candidate.pt').read_bytes()).hexdigest())
(R/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
