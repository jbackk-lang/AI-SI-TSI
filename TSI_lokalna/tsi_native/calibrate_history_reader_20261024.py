"""Conservative weight interpolation, qualified on old examples and actual prompt compatibility."""
import copy,hashlib,json,torch
from pathlib import Path
from conversation_frame_reader import FrameModel,ConversationFrameReader,features,GOALS,TAGS,tokens
W=Path(__file__).resolve().parent;root=W/'language-foundation-20261024-v1';R=root/'history-dependent-1/reader-calibration';R.mkdir(exist_ok=True)
assert not (R/'result.json').exists(),'Preserve earlier calibration'
torch.set_num_threads(1)
original=root/'current-query-memory-1/reader.pt';trained=root/'history-dependent-1/reader-training/checking.pt'
a=torch.load(original,weights_only=True,map_location='cpu')['weights'];b=torch.load(trained,weights_only=True,map_location='cpu')['weights']
old=ConversationFrameReader(original)
base=json.loads((W/'unified-conversation-reader-20261024-v2/data.json').read_text(encoding='utf-8'))
extra=json.loads((root/'history-dependent-1/reader-training/data.json').read_text(encoding='utf-8'))['new_examples']
core=[r for r in json.loads((root/'dataset.json').read_text(encoding='utf-8'))['train'] if r['stage']==0]
def effective(d):return d['goal'] if d['accepted'] else 'other'
def correct(r,d):
 expected={}
 for word,tag in zip(tokens(r['text']),r['roles']):
  if tag!='O':expected.setdefault(tag,[]).append(int(word))
 return d['accepted'] and d['goal']==r['goal'] and d['bindings']==expected
qualified=[r for r in base['train']+base['held_out'] if correct(r,old.read(r['text']))]
baseline_goals=[effective(old.read(r['user'])) for r in core]
initial=sum(correct(r,old.read(r['text'])) for r in extra)
best_score=initial;best_alpha=0.;best=copy.deepcopy(a);rows=[]
for alpha in (1.,.95,.9,.85,.8,.7,.6,.5,.3):
 weights={name:a[name]+alpha*(b[name]-a[name]) if a[name].is_floating_point() else a[name] for name in a}
 path=R/'checking.pt';torch.save(dict(schema='tsi.dialogue.reader/1',weights=weights),path)
 reader=ConversationFrameReader(path)
 retained=sum(correct(r,reader.read(r['text'])) for r in qualified)
 compatible=all(effective(reader.read(r['user']))==g for r,g in zip(core,baseline_goals))
 learned=sum(correct(r,reader.read(r['text'])) for r in extra)
 item=dict(alpha=alpha,old_correct=retained,old_total=len(qualified),core_prompt_compatibility=compatible,new_correct=learned,new_total=len(extra))
 rows.append(item);print(json.dumps(item),flush=True)
 if retained==len(qualified) and compatible and learned>best_score:
  best=copy.deepcopy(weights);best_score=learned;best_alpha=alpha
target=R/'reader.pt';torch.save(dict(schema='tsi.dialogue.reader/1',weights=best),target)
report=dict(selected_alpha=best_alpha,initial_new_correct=initial,new_correct=best_score,new_total=len(extra),
    new_unique_texts=len({r['text'] for r in extra}),old_correct=len(qualified),old_total=len(qualified),
    sha256=hashlib.sha256(target.read_bytes()).hexdigest(),core_prompt_compatibility=True,
    actual_reply_check_pending=True,selection_uses_teaching_and_protected_examples=True,held_dialogue_targets_used=False,
    method='Linear interpolation of original and trained reader weights; no runtime command mapping',rows=rows)
(R/'result.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in report.items() if k!='rows'}),flush=True)
