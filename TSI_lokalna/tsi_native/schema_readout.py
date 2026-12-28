"""Decode compiled binary flags explicitly when reading trainable lexical weights.

Neural encoders still consume continuous vectors. The finite-state schema reader
uses binary flags, so a tiny nonzero residual must not become a new logical event.
"""
import types
import torch
from torch.nn import functional as F


@torch.inference_mode()
def stable_schema_read(self, words):
    if len(words) > 256:
        raise ValueError('Polecenie przekracza 256 słów czytnika.')
    device = self.input_matrix.weight.device
    raw = self.input_matrix(torch.tensor([self.word_ids.get(w, 0) for w in words], dtype=torch.long, device=device))
    if not len(words):
        return [], []
    c = len(self.columns)
    relevant = raw[:, :c + 3]
    if not bool(torch.isfinite(relevant).all()):
        raise ValueError('Nonfinite lexical schema flag')
    if bool(((relevant < -.5) | (relevant > 1.5)).any()):
        raise ValueError('Lexical schema flag outside binary decoding range')
    flags = relevant >= .5
    negative = flags[:, self.columns.index('negative')]
    next_only = torch.cat([flags[1:, c + 2], torch.zeros(1, dtype=torch.bool, device=device)])
    compute = flags[:, self.columns.index('compute')] | flags[:, self.columns.index('operator_verb')]
    events = flags[:, c + 1].long() + 2 * flags[:, c].long() + 4 * compute.long() + 8 * (negative & ~next_only).long()
    state = 0
    states = []
    for event in events.tolist():
        logits = self.transition(F.one_hot(torch.tensor(state * 16 + event, device=device), 64).float())
        state = int(logits.argmax())
        states.append(state)
    return flags[:, :c].to(raw.dtype).tolist(), states


def install_schema_readout(schema):
    if getattr(schema, '_stable_readout_installed', False):
        return
    schema._legacy_read = schema.read
    schema.read = types.MethodType(stable_schema_read, schema)
    schema._stable_readout_installed = True
