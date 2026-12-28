"""Inflection-aware neural query focus, trained with mined hard negatives."""
from pathlib import Path
import copy,hashlib,json,random,sqlite3,time,torch
from torch.nn import functional as F
from entry_memory_runtime import restore_entry_runtime,FocusedEntryAddressMatrix,lexical_vectors,WORD,entry_layout
from entry_lexical_forms import install_lexical_forms
W=Path(__file__).resolve().parent;R=W/'focused-entry-address-20261025-v1';R.mkdir(exist_ok=True)
assert not (R/'protocol.json').exists(),'Preserve earlier run'
torch.set_num_threads(2);torch.manual_seed(251025);rng=random.Random(251025);started=time.monotonic()
parent=W/'entry-address-training-20261025-v1';base=torch.load(parent/'candidate.pt',weights_only=True,map_location='cpu')
runtime,guard=restore_entry_runtime(base);source=runtime.encoders.eval().requires_grad_(False);decoder=runtime.decoder.eval().requires_grad_(False)
install_lexical_forms(runtime,W/'data/entry_lexicon/forms.sqlite');source._entry_address_version=2
address=FocusedEntryAddressMatrix(source.cores[1].width)
missing,unexpected=address.load_state_dict(decoder.entry_address.state_dict(),strict=False)
assert not unexpected and all(n.startswith('focus.') for n in missing)
decoder.entry_address=address;address.requires_grad_(True)
lexicon=source._entry_lexical_forms;data=json.loads((parent/'data.json').read_text(encoding='utf-8'))
seen=json.loads((parent/'fresh-address-challenges.json').read_text(encoding='utf-8'))['answers']
reserved={m.group().casefold() for row in seen for text in [row['question'],*row['sources']] for m in WORD.finditer(text)}
reserved|={a for word in list(reserved) for a in lexicon.alternatives(word)}
heads=[row[0] for row in lexicon.connection.execute("SELECT lemma FROM heads WHERE pos='noun' AND length(lemma) BETWEEN 4 AND 11 ORDER BY lemma") if row[0].isalpha() and row[0] not in reserved]
rng.shuffle(heads);train_heads=heads[:64];dev_heads=heads[64:80];blind_heads=heads[80:96]
assert not (set(train_heads)&set(dev_heads) or set(train_heads)&set(blind_heads) or set(dev_heads)&set(blind_heads))
templates=['Co oznacza {w}?','Wyjaśnij słowo {w}.','Podaj znaczenie {w}.','Jak rozumiesz {w} w tym opisie?','W notatce {w} oznacza co?','What does {w} mean here?','Explain {w}.','Tell me the meaning of {w} in this note.']
instruction_nouns=('znaczenie','słowo','opis','definicja')
records={}
def lexical_set(names,split):
 with torch.no_grad():
  key_vectors=[lexical_vectors(source,'Wyjaśnij '+name+'.',name)[1].mean(0) for name in names]
 normalized=F.normalize(torch.stack(key_vectors),dim=-1);similarity=normalized@normalized.T
 result=[]
 for i,name in enumerate(names):
  forms=[r[0] for r in lexicon.connection.execute('SELECT DISTINCT form FROM forms WHERE lemma=? ORDER BY form',(name,)) if r[0].isalpha()]
  forms=[f for f in forms if f!=name] or [name]
  variants=[name,forms[rng.randrange(len(forms))]]
  neighbors=[j for j in similarity[i].argsort(descending=True).tolist() if j!=i and not (set(lexicon.alternatives(names[j]))&set(lexicon.alternatives(name)))][:2]
  for j,form in enumerate(variants):
   query=templates[(i+3*j)%len(templates)].format(w=form)
   result.append(dict(question=query,key=name,label=1.,head=name))
   for neighbor in neighbors:result.append(dict(question=query,key=names[neighbor],label=0.,head=name))
   for noun in instruction_nouns:
    if noun in query.casefold() and noun not in lexicon.alternatives(form):result.append(dict(question=query,key=noun,label=0.,head=name))
 return result
for split,names in [('train',train_heads),('dev',dev_heads),('blind',blind_heads)]:records[split]=lexical_set(names,split)
# Genuine requests about words that also occur as instruction nouns.
for i,name in enumerate(instruction_nouns):
 records['train'].append(dict(question='Co oznacza słowo '+name+'?',key=name,label=1.,head=name))
 for other in instruction_nouns:
  if other!=name:records['train'].append(dict(question='Co oznacza słowo '+name+'?',key=other,label=0.,head=name))

def meaning_records(rows):
 result=[];tok=source._tokenizer
 for row in rows:
  enc=tok.encode(row['prompt']);ids=torch.tensor([tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+enc.ids+[tok.token_to_id('[ASSISTANT]')])
  question,entries=entry_layout(source,ids,len(ids))
  result.extend(dict(question=question,key=e['key'],label=float(e['key'].casefold()==row['entity'].casefold()),head=row['entity']) for e in entries)
 return result
records['meaning_train']=meaning_records(data['train']);records['meaning_dev']=meaning_records(data['dev']);records['meaning_regression']=meaning_records(data['held'])
(R/'data.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')
lexical_provenance=json.loads((W/'data/entry_lexicon/provenance.json').read_text(encoding='utf-8'))
protocol=dict(parent_sha256=hashlib.sha256((parent/'candidate.pt').read_bytes()).hexdigest(),train_records=len(records['train'])+len(records['meaning_train']),development_records=len(records['dev']),blind_records=len(records['blind']),mined_train_heads=train_heads,mined_dev_heads=dev_heads,mined_blind_heads=blind_heads,trainable='Entry address metric, scalar calibration and query focus only',original_encoder_and_generator_frozen=True,blind_used_for_training_or_selection=False,lexical_snapshot_sha256=lexical_provenance['sha256'],production_changed=False)
(R/'protocol.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(dict(phase='prepared',**{k:v for k,v in protocol.items() if not k.startswith('mined_')})),flush=True)
vector_cache={}
def tensors(row):
 key=row['question'],row['key']
 if key not in vector_cache:
  with torch.no_grad():vector_cache[key]=tuple(v.detach() for v in lexical_vectors(source,*key))
 return (*vector_cache[key],torch.tensor(row['label']))
@torch.no_grad()
def evaluate(rows):
 values=[(address(q,k),label) for row in rows for q,k,label in [tensors(row)]]
 return dict(correct=sum(bool((z>0)==(label>0)) for z,label in values),total=len(values),loss=float(torch.stack([F.binary_cross_entropy_with_logits(z,label) for z,label in values]).mean()))
train=records['train']+records['meaning_train'];dev=records['dev'];meaning_dev=records['meaning_dev']
initial_dev=evaluate(dev);initial_meaning=evaluate(meaning_dev);initial_blind=evaluate(records['blind'])
best=(initial_meaning['correct'],initial_dev['correct'],-initial_dev['loss']);safe=copy.deepcopy(address.state_dict());selected=0
optimizer=torch.optim.AdamW(address.parameters(),lr=1e-3,weight_decay=0)
for step in range(1,241):
 optimizer.zero_grad(set_to_none=True);batch=rng.sample(train,min(32,len(train)))
 loss=torch.stack([F.binary_cross_entropy_with_logits(address(q,k),label) for row in batch for q,k,label in [tensors(row)]]).mean()
 loss.backward();torch.nn.utils.clip_grad_norm_(address.parameters(),1.,error_if_nonfinite=True);optimizer.step()
 if step%40:continue
 m=evaluate(meaning_dev);v=evaluate(dev);key=m['correct'],v['correct'],-v['loss']
 print(json.dumps(dict(phase='focused_address_training',step=step,development=v,meaning_development=m)),flush=True)
 if key>best:best=key;safe=copy.deepcopy(address.state_dict());selected=step
torch.save(dict(address=address.state_dict(),step=240,production_enabled=False),R/'last-unselected-address.pt');address.load_state_dict(safe);address.requires_grad_(False)
after_dev=evaluate(dev);after_blind=evaluate(records['blind']);after_meaning=evaluate(records['meaning_regression'])
for name,value in source.state_dict().items():assert torch.equal(value.cpu(),base['encoder_checkpoint']['weights'][name]),name
for name,value in base['generator_weights'].items():
 if not name.startswith('entry_address.'):assert torch.equal(value,decoder.state_dict()[name].cpu()),name
cp={**base,'entry_address_version':2,'entry_lexical_forms':{'sha256':lexical_provenance['sha256'],'resource':'data/entry_lexicon/forms.sqlite'},'generator_weights':{k:v.detach().cpu().clone() for k,v in decoder.state_dict().items()},'parent_checkpoint_sha256':protocol['parent_sha256']}
path=R/'candidate.pt';torch.save(cp,path)
result=dict(selected_step=selected,lexical_development_before=initial_dev,lexical_development_after=after_dev,blind_before=initial_blind,blind_after=after_blind,meaning_regression=after_meaning,original_encoder_and_generator_weights_unchanged=True,frozen_rules_unchanged=guard.verify(),checkpoint='candidate.pt',sha256=hashlib.sha256(path.read_bytes()).hexdigest(),seconds=round(time.monotonic()-started,1),production_changed=False)
(R/'address-result.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
