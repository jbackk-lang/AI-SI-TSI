"""Learn generic boundary penalties from disjoint dictionary word families."""
from pathlib import Path
import bisect,copy,hashlib,json,random,torch
from torch.nn import functional as F
from entry_memory_runtime import restore_entry_runtime,BoundaryEntryAddressMatrix,lexical_vectors,WORD
W=Path(__file__).resolve().parent;R=W/'boundary-entry-address-20261025-v1';R.mkdir(exist_ok=True)
assert not (R/'protocol.json').exists(),'Preserve previous run'
torch.set_num_threads(2);torch.manual_seed(251026);rng=random.Random(251026)
P=W/'focused-entry-address-20261025-v1';base=torch.load(P/'candidate.pt',weights_only=True,map_location='cpu');runtime,guard=restore_entry_runtime(base)
source=runtime.encoders.eval().requires_grad_(False);decoder=runtime.decoder.eval().requires_grad_(False)
address=BoundaryEntryAddressMatrix(source.cores[1].width);missing,unexpected=address.load_state_dict(decoder.entry_address.state_dict(),strict=False)
assert missing==['length_weights'] and not unexpected
decoder.entry_address=address;source._entry_address_version=3;address.requires_grad_(False);address.length_weights.requires_grad_(True)
lexicon=source._entry_lexical_forms;old=json.loads((P/'data.json').read_text(encoding='utf-8'))
observed=json.loads((W/'entry-address-training-20261025-v1/fresh-address-challenges.json').read_text(encoding='utf-8'))['answers']
reserved={row['head'] for values in old.values() for row in values}
reserved|={m.group().casefold() for row in observed for text in [row['question'],*row['sources']] for m in WORD.finditer(text)}
reserved|={v for word in list(reserved) for v in lexicon.alternatives(word)}
heads=sorted({r[0] for r in lexicon.connection.execute("SELECT lemma FROM heads WHERE pos='noun' AND length(lemma) BETWEEN 3 AND 10") if r[0].isalpha() and r[0] not in reserved})
families=[];used=set()
for word in sorted(heads,key=lambda w:(len(w),w)):
 if not 3<=len(word)<=5 or word in used:continue
 begin=bisect.bisect_right(heads,word);end=bisect.bisect_left(heads,word+'\uffff')
 neighbors=sorted((x for x in heads[begin:end] if x not in used and len(x)<=len(word)+5 and not set(lexicon.alternatives(x))&set(lexicon.alternatives(word))),key=lambda x:(len(x),x))
 if neighbors:
  pair=[word,neighbors[0]];families.append(pair);used.update(pair)
 if len(families)>=160:break
assert len(families)>=72
rng.shuffle(families);splits={'train':families[:48],'dev':families[48:60],'blind':families[60:72]}
templates=['Co oznacza {w}?','Podaj znaczenie {w}.','Wyjaśnij słowo {w}.','What does {w} mean here?']
records={}
for split,pairs in splits.items():
 rows=[]
 for i,(a,b) in enumerate(pairs):
  for word,other in ((a,b),(b,a)):
   for j in range(2):
    question=templates[(i+j)%len(templates)].format(w=word)
    rows.extend([dict(question=question,key=word,label=1.),dict(question=question,key=other,label=0.)])
 records[split]=rows
(R/'data.json').write_text(json.dumps(dict(families=splits,records=records),ensure_ascii=False,indent=2),encoding='utf-8')
protocol=dict(train_records=len(records['train']),dev_records=len(records['dev']),blind_records=len(records['blind']),word_families_disjoint=True,observed_failure_words_excluded=True,trainable_parameters=2,previous_address_metric_and_focus_frozen=True,original_encoder_and_generator_frozen=True,blind_used_for_training_or_selection=False,production_changed=False)
(R/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8');print(json.dumps(dict(phase='prepared',**protocol)),flush=True)
cache={}
def tensors(row):
 key=row['question'],row['key']
 if key not in cache:
  with torch.no_grad():cache[key]=tuple(v.detach() for v in lexical_vectors(source,*key))
 return *cache[key],torch.tensor(row['label'])
@torch.no_grad()
def evaluate(rows):
 values=[(address(q,k),label) for row in rows for q,k,label in [tensors(row)]]
 return dict(correct=sum(bool((z>0)==(label>0)) for z,label in values),total=len(values),loss=float(torch.stack([F.binary_cross_entropy_with_logits(z,label) for z,label in values]).mean()))
initial_dev=evaluate(records['dev']);initial_blind=evaluate(records['blind']);initial_old=evaluate(old['dev']);initial_meaning=evaluate(old['meaning_dev'])
best=(initial_meaning['correct'],initial_old['correct'],initial_dev['correct'],-initial_dev['loss']);safe=address.length_weights.detach().clone();selected=0
optimizer=torch.optim.AdamW([address.length_weights],lr=.1,weight_decay=0)
train=records['train']+old['train']+old['meaning_train']
for step in range(1,161):
 optimizer.zero_grad(set_to_none=True);batch=rng.sample(train,32)
 loss=torch.stack([F.binary_cross_entropy_with_logits(address(q,k),label) for row in batch for q,k,label in [tensors(row)]]).mean()
 loss.backward();optimizer.step()
 if step%40:continue
 dev=evaluate(records['dev']);previous=evaluate(old['dev']);meaning=evaluate(old['meaning_dev']);score=meaning['correct'],previous['correct'],dev['correct'],-dev['loss']
 print(json.dumps(dict(phase='boundary_learning',step=step,development=dev,old_development=previous,length_weights=address.length_weights.detach().tolist())),flush=True)
 if score>best:best=score;safe=address.length_weights.detach().clone();selected=step
torch.save(address.state_dict(),R/'last-unselected-address.pt')
with torch.no_grad():address.length_weights.copy_(safe)
address.requires_grad_(False);after_blind=evaluate(records['blind'])
for name,value in source.state_dict().items():assert torch.equal(value.cpu(),base['encoder_checkpoint']['weights'][name]),name
for name,value in base['generator_weights'].items():
 if not name.startswith('entry_address.'):assert torch.equal(value,decoder.state_dict()[name].cpu()),name
cp={**base,'entry_address_version':3,'generator_weights':{k:v.detach().cpu().clone() for k,v in decoder.state_dict().items()},'parent_checkpoint_sha256':hashlib.sha256((P/'candidate.pt').read_bytes()).hexdigest()}
path=R/'candidate.pt';torch.save(cp,path)
result=dict(selected_step=selected,blind_before=initial_blind,blind_after=after_blind,development_before=initial_dev,development_after=evaluate(records['dev']),old_development_after=evaluate(old['dev']),meaning_regression_after=evaluate(old['meaning_regression']),length_weights=address.length_weights.tolist(),checkpoint='candidate.pt',sha256=hashlib.sha256(path.read_bytes()).hexdigest(),original_encoder_and_generator_weights_unchanged=True,frozen_rules_unchanged=guard.verify(),production_changed=False)
(R/'address-result.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
