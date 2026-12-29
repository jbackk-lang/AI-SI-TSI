from pathlib import Path
w=Path('work/tsi-native-source');s=(w/'train_joint.py').read_text(encoding='utf-8')
s=s.replace('from joint_source import JointSource','from full_text_source import FullTextSource\nimport sys\nsys.path.insert(0, r"C:/Users/jback/Downloads/a/AI-SI-TSI/TSI")\nfrom tsi_shared.unified import restore')
s=s.replace("OUT = W / 'joint-v1'","OUT = W / 'full-text-v1'")
s=s.replace('model = JointSource(base)', '''retained_path = Path('C:/Users/jback/Downloads/a/AI-SI-TSI/TSI/tsi_shared/artifacts/shared_evidence/model.pt')
retained = restore(torch.load(retained_path, weights_only=True, map_location='cpu'))
model = FullTextSource(base, retained)
previous = torch.load(W/'joint-v1/candidate.pt', weights_only=True, map_location='cpu')
loaded = model.load_state_dict(previous['weights'], strict=False)
assert not loaded.unexpected_keys
assert all(not key.startswith(('base.', 'query.', 'key.', 'select_query.', 'select_key.', 'none.', 'gate.')) for key in loaded.missing_keys)''')
s=s.replace("if not name.startswith('base.')], 'lr': .0005", "if not name.startswith('base.') and p.requires_grad], 'lr': .0003")
s=s.replace('range(1, 301)', 'range(1, 151)').replace('step % 25', 'step % 25')
s=s.replace('test = generate(packed[\'test\'])', '''test = []
# Compare a fixed balanced subset, without using it to select weights.
for kind in ['source_definition','dialogue_grounded','missing_source','free_dialogue']:
    test += generate([row for row in packed['test'] if row[0].get('kind') == kind][:8])''')
s=s.replace("'h512_changed': False", "'h512_changed': False, 'full_prompt_through_h512': True, 'branch_trace': model.trace, 'trainable_parameters': sum(p.numel() for p in model.parameters() if p.requires_grad)")
s=s.replace("'source_sha256': hashlib", "'retained_sha256': hashlib.sha256(retained_path.read_bytes()).hexdigest(), 'source_sha256': hashlib")
(w/'train_full_text.py').write_text(s,encoding='utf-8')
print('Prepared bounded joint training with full-text H512 memory and role matrix')
