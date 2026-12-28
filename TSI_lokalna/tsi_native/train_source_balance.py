"""Counterbalance source identity and document order in generator training."""
from pathlib import Path
import ast,copy,hashlib,json,random,re,sys,time,torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent;OUT=W/'source-balance-v1';OUT.mkdir(exist_ok=True)
if (OUT/'history.json').exists():raise RuntimeError('Preserve previous run')
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from full_text_source import restore_full_text
torch.set_num_threads(2);torch.manual_seed(2026102103);random.seed(2026102103)
source=W/'full-text-v1/model.pt';cp=torch.load(source,weights_only=True);model=restore_full_text(cp);tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
tree=ast.parse((W/'train_full_text.py').read_text(encoding='utf-8'))
names=('encode','batch','loss','generate')
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names],type_ignores=[]),'training-functions','exec'))
def swap(s):return s.replace('[S1]','[TMP]').replace('[S2]','[S1]').replace('[TMP]','[S2]')
def variants(row):
    rows=[row]
    if row.get('expected_source') in ('S1','S2'):
        rows.append({**row,'prompt':swap(row['prompt']),'answer':swap(row['answer']),'expected_source':'S2' if row['expected_source']=='S1' else 'S1'})
    for item in list(rows):
        lines=item['prompt'].splitlines();positions=[i for i,s in enumerate(lines) if re.match(r'^\[S[12]\]',s)]
        if len(positions)==2:
            lines[positions[0]],lines[positions[1]]=lines[positions[1]],lines[positions[0]]
            rows.append({**item,'prompt':'\n'.join(lines)})
    return rows
data=json.loads((W/'curriculum.json').read_text(encoding='utf-8'))
training=[v for row in data['train'] for v in variants(row)]
dev=[]
for kind in ['dialogue_grounded','source_definition','missing_source','free_dialogue']:
    dev.extend(v for row in [r for r in data['dev'] if r.get('kind')==kind][:3] for v in variants(row))
assert not {r['prompt'] for r in training}&{r['prompt'] for r in dev}
packed_train=[(r,encode(r)) for r in training];packed_dev=[(r,encode(r)) for r in dev]
retention=[(r,encode(r)) for r in data['retention']]
groups={}
for row in packed_train:groups.setdefault(row[0].get('kind','previous_instruction'),[]).append(row)
@torch.inference_mode()
def assess(rows):
    model.eval();return sum(float(loss(rows[i:i+4]))*len(rows[i:i+4]) for i in range(0,len(rows),4))/len(rows)
baseline={'dev':assess(packed_dev),'retention':assess(retention)}
(OUT/'dataset.json').write_text(json.dumps({'train':training,'dev':dev},ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'baseline':baseline,'train_rows':len(training),'dev_rows':len(dev),'all_decoder_trainable':all(p.requires_grad for p in model.base.parameters())}),flush=True)
optimizer=torch.optim.AdamW([{'params':model.base.parameters(),'lr':.00007},{'params':[p for n,p in model.named_parameters() if not n.startswith('base.') and p.requires_grad],'lr':.0002}],weight_decay=.01)
best=baseline['dev'];selected=0;history=[];started=time.perf_counter();bad=0
for step in range(1,201):
    model.train();chosen=[random.choice(groups[random.choice(list(groups))]) for _ in range(4)]
    value=loss(chosen)
    if not torch.isfinite(value):raise RuntimeError('Nonfinite loss')
    optimizer.zero_grad(set_to_none=True);value.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1);optimizer.step()
    if step%25==0:
        score=assess(packed_dev);ret=assess(retention)
        item={'step':step,'dev_loss':score,'retention_loss':ret,'seconds':round(time.perf_counter()-started,1)};history.append(item)
        if score<best and ret<=baseline['retention']*1.15:
            best=score;selected=step;save={**cp,'weights':copy.deepcopy(model.state_dict()),'step':step};torch.save(save,OUT/'model.pt')
        bad=bad+1 if score>best*1.3 else 0
        (OUT/'history.json').write_text(json.dumps({'baseline':baseline,'selected_step':selected,'history':history},indent=2),encoding='utf-8')
        print(json.dumps(item),flush=True)
        if ret>baseline['retention']*1.5 or bad>=2 or time.perf_counter()-started>420:break
if not selected:torch.save(cp,OUT/'model.pt')
model.load_state_dict(torch.load(OUT/'model.pt',weights_only=True)['weights'])
# Frozen checkpoint before full-output comparison; balanced development probe.
probe=[]
for kind in ['dialogue_grounded','source_definition']:
    for row in [r for r in data['dev'] if r.get('kind')==kind][:2]:probe.extend(variants(row)[:2])
candidate=generate([(r,encode(r)) for r in probe])
model.load_state_dict(cp['weights']);base=generate([(r,encode(r)) for r in probe])
def summary(rows):
    return {'exact':sum(r['exact'] for r in rows),'selection':sum(r['correct_selection'] for r in rows),'n':len(rows),'by_kind':{k:{'exact':sum(r['exact'] for r in rows if r['kind']==k),'selection':sum(r['correct_selection'] for r in rows if r['kind']==k),'n':sum(r['kind']==k for r in rows)} for k in ['dialogue_grounded','source_definition']}}
report={'deployed':False,'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'selected_step':selected,'history':history,'baseline':summary(base),'candidate':summary(candidate),'baseline_outputs':base,'candidate_outputs':candidate,'scope':'Counterbalanced training; development generation is diagnostic, not independent proof.'}
(OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:report[k] for k in ['selected_step','baseline','candidate','deployed']}),flush=True)
