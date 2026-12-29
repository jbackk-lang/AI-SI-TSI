"""Internally loaded TSI evidence transformer with independent source audit."""
from pathlib import Path
import hashlib
import json

FIELDS = ('entity', 'relation', 'value', 'scope')
STATES = ('T', 'F', 'U', 'U')
REASONS = ('supported', 'refuted', 'missing', 'conflict')


def checked(slots):
    facts, query = slots['facts'], slots['query']
    if not isinstance(facts, list) or not 0 <= len(facts) <= 64:
        raise ValueError('Supply 0–64 explicit facts.')
    for row in [query] + facts:
        if not isinstance(row, dict) or any(not isinstance(row.get(k), str) or not 1 <= len(row[k]) <= 160 for k in FIELDS):
            raise ValueError('Each fact and query needs entity, relation, value and scope.')
    for fact in facts:
        if not isinstance(fact.get('positive'), bool):
            raise ValueError('Fact polarity must be an explicit boolean.')
        if not isinstance(fact.get('source'), str) or not fact['source'].strip():
            raise ValueError('Every fact requires a source identifier.')
    return facts, query


class EvidenceService:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.model = None

    def load(self):
        if self.model is not None:
            return
        import torch
        from .evidence_model import EvidenceReader
        from .timdr_transformer import Config
        self.meta = json.loads((self.folder/'active.json').read_text(encoding='utf-8'))
        if not self.meta.get('enabled') or not self.meta.get('qualified'):
            raise ValueError('Shared evidence model is not qualified.')
        path = self.folder/'model.pt'
        if hashlib.sha256(path.read_bytes()).hexdigest() != self.meta['sha256']:
            raise ValueError('Shared evidence checkpoint checksum mismatch.')
        cp = torch.load(path, weights_only=True, map_location='cpu')
        if cp['format'] != 'tsi_evidence_matrix_v1':
            raise ValueError('Shared evidence checkpoint format mismatch.')
        self.model = EvidenceReader(Config(**cp['config']))
        self.model.load_state_dict(cp['weights'])
        self.model.eval()

    def __call__(self, slots):
        facts, query = checked(slots)
        self.load()
        import torch
        matrix = [[float((f['entity'],f['scope']) == (query['entity'],query['scope'])),
                   float((f['relation'],f['value']) == (query['relation'],query['value'])),
                   float(f['positive']), float(not f['positive'])] for f in facts]
        with torch.inference_mode():
            output = self.model(torch.tensor([matrix or [[0.,0.,0.,0.]]]))
            probabilities = output['evidence_logits'].softmax(-1)[0]
            predicted = int(probabilities.argmax())
        evidence = [f for f in facts if all(f[k] == query[k] for k in FIELDS)]
        signs = {f['positive'] for f in evidence}
        expected = 0 if signs == {True} else 1 if signs == {False} else 3 if len(signs) == 2 else 2
        return {'status': 'evidence_checked', 'state': STATES[expected],
                'reason': REASONS[expected], 'neural_reason': REASONS[predicted],
                'audit': 'confirmed' if predicted == expected else 'exact_audit_fallback',
                'confidence': float(probabilities.max()), 'model_id': self.meta['model_id'],
                'evidence': evidence, 'query': query,
                'matrix': {'columns': ['entity_scope_match', 'relation_value_match', 'positive', 'negative'], 'rows': matrix},
                'scope': 'Explicit typed source facts only; not verification of external reality.'}
