"""New preserved run: balance dialogue goals, rehearse, emphasize word endings."""
from pathlib import Path
W=Path(__file__).resolve().parent
source=(W/'train_unified_conversation_20261024.py').read_text(encoding='utf-8')
source=source.replace("R=W/'unified-conversation-20261024-v1'","R=W/'unified-conversation-20261024-v2'")
source=source.replace('241041','241042')
source=source.replace("data=generator_data(tok);teach=data['train']",'''data=generator_data(tok);teach=data['train']
groups={}
for example in teach:
    goal=example['prompt'].split('Cel: ',1)[1].split('.',1)[0]
    groups.setdefault(goal,[]).append(example)
goal_names=sorted(groups)
''')
source=source.replace("training_examples=len(teach),protected_examples=48,", "training_examples=len(teach),protected_examples=48,goal_counts={k:len(v) for k,v in groups.items()},sampling='Uniform dialogue goal, then example; all held-out conversation texts excluded',ending_loss='Last four target tokens weighted 1.5, normalized; no forced minimum generation length',")
source=source.replace("batch=[(r,False) for r in rng.sample(teach,3)]+[(r,True) for r in rng.sample(anchors,3)]", "batch=[(rng.choice(groups[g]),False) for g in rng.sample(goal_names,3)]+[(r,True) for r in rng.sample(anchors,3)]")
source=source.replace("loss=F.cross_entropy(z,gold)\n        if replay:", """if replay:loss=F.cross_entropy(z,gold)
        else:
            token_losses=F.cross_entropy(z,gold,reduction='none')
            ending_weights=torch.ones_like(token_losses);ending_weights[-4:]=1.5
            loss=(token_losses*ending_weights).sum()/ending_weights.sum()
        if replay:""")
assert source.count('Uniform dialogue goal')==1 and 'rng.sample(teach,3)' not in source
compile(source,'train_balanced_dialogue_20261024.py','exec')
target=W/'train_balanced_dialogue_20261024.py'
if target.exists():assert target.read_text(encoding='utf-8')==source
else:target.write_text(source,encoding='utf-8')
print('Prepared separate balanced training run; accepted weights unchanged.')
