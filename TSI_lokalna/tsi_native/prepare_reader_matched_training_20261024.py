"""Prepare preserved v3: serving reader inputs and protected rehearsal."""
from pathlib import Path
W=Path(__file__).resolve().parent
source=(W/'train_balanced_dialogue_20261024.py').read_text(encoding='utf-8')
source=source.replace("R=W/'unified-conversation-20261024-v2'","R=W/'unified-conversation-20261024-v3'").replace('241042','241043')
source=source.replace("goal=example['prompt'].split('Cel: ',1)[1].split('.',1)[0]","goal=example['teaching_goal']")
source=source.replace("loss=loss+4*F.kl_div", "loss=loss+8*F.kl_div")
source=source.replace("loss=loss+2*F.relu", "loss=loss+4*F.relu")
source=source.replace("rehearsal='3 teaching + 3 protected per update; KL=4 and margin=2'", "rehearsal='3 teaching + 3 protected per update; KL=8 and margin=4',reader_inputs='Same actual reader and acceptance threshold as serving; annotated goal used only for topic balancing'")
assert "goal=example['teaching_goal']" in source
assert 'KL=8 and margin=4' in source
compile(source,'train_reader_matched_dialogue_20261024.py','exec')
target=W/'train_reader_matched_dialogue_20261024.py'
if target.exists():assert target.read_text(encoding='utf-8')==source
else:target.write_text(source,encoding='utf-8')
print('Prepared v3: actual-reader input, semantic-topic balancing, stronger protected rehearsal.')
