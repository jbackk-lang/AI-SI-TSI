from pathlib import Path
import sys, json, copy, hashlib, torch
from tokenizers import Tokenizer
W = Path(__file__).resolve().parent
sys.path.append((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
from cross_attention_decoder import CrossAttentionDecoder
from direct_decoder_runtime import DirectDecoderRuntime
from logic_weight_guard import LogicWeightGuard
from reference_checked_runtime import ReferenceCheckedRuntime
from audit_relational_reference import controlled_frame

torch.set_num_threads(1)
P = W / 'end-to-end-relations-adaptive-20261023-v1'
R = W / 'frozen-reference-cycle-20261023-v1'
R.mkdir(exist_ok=True)
if (R / 'candidate.pt').exists():
    raise RuntimeError('Preserve previous experiment')
cp = torch.load(P / 'candidate.pt', weights_only=True, map_location='cpu')
source = restore_joint(cp['encoder_checkpoint']).eval()
original = torch.load(W / 'joint-rehearsal-protected-v1/candidate.pt', weights_only=True, map_location='cpu')['weights']
state = source.state_dict()
with torch.no_grad():
    for name in state:
        if '.matrix_schema.' in name or name.startswith('logic_'):
            state[name].copy_(original[name])
source.load_state_dict(state)
guard = LogicWeightGuard(source)
decoder = CrossAttentionDecoder(context_width=cp['cross_attention_context_width'], **cp['generator_config'])
decoder.load_state_dict(cp['generator_weights'])
runtime = DirectDecoderRuntime(source, decoder, Tokenizer.from_str(cp['tokenizer_json']))
checked = ReferenceCheckedRuntime(runtime, guard)
saved = {k: v for k, v in cp.items() if k not in ('optimizer', 'torch_rng', 'sample_rng', 'adaptive_schema_policy')}
saved.update(encoder_checkpoint={**cp['encoder_checkpoint'], 'weights': copy.deepcopy(source.state_dict())},
             frozen_logic_policy=guard.manifest(),
             parent_checkpoint_sha256=hashlib.sha256((P / 'candidate.pt').read_bytes()).hexdigest(),
             experiment='Original schema restored and frozen; automatic reference check and bounded neural revision.')
torch.save(saved, R / 'candidate.pt')
data = json.loads((P / 'dataset.json').read_text(encoding='utf-8'))
cases = [{'prompt': row['prompt'], 'frame': controlled_frame(row['prompt']), 'kind': 'relations'}
         for pair in data['known_logic_pairs_used_for_training'] for row in pair]
states = json.loads((P / 'logical-states-diagnostic.json').read_text(encoding='utf-8'))
cases += [{'prompt': row['prompt'], 'frame': {**row['frame'], 'claim_value': 'czerwony'},
           'kind': row['state']} for row in states['outputs']]
rows = []
for i, case in enumerate(cases, 1):
    result = checked.answer(case['prompt'], case['frame'], max_revisions=1)
    rows.append({**case, **result})
    (R / 'partial-results.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'completed': i, 'total': len(cases), 'kind': case['kind'],
                      'initial_correct': result['attempts'][0]['evaluation']['correct'],
                      'final_correct': result['verified']}, ensure_ascii=False), flush=True)
guard.verify()
groups = {kind: {'initial_correct': sum(r['attempts'][0]['evaluation']['correct'] for r in rows if r['kind'] == kind),
                 'final_correct': sum(r['verified'] for r in rows if r['kind'] == kind),
                 'total': sum(r['kind'] == kind for r in rows)} for kind in {r['kind'] for r in rows}}
report = {'by_kind': groups, 'outputs': rows, 'frozen_schema_verified': True,
          'reference_replaced_model_output': False, 'deployed': False,
          'scope': 'Controlled experiment: frozen original schema, same remaining learned weights, no further training. Initial and assisted neural answers logged separately.'}
(R / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({k: v for k, v in report.items() if k != 'outputs'}, ensure_ascii=False), flush=True)
