"""TSI evidence-conditioned recurrent decoder with a learned copy distribution.

The existing reader and language backbone are retained. Source-reading logits
condition every decoding step; targets are never part of the source memory.
No answer templates or entity-specific substitutions occur in this runtime.
"""
import math
import torch
from torch import nn
from torch.nn import functional as F
from neural_span_reader import encode_question


class EvidenceGenerator(nn.Module):
    def __init__(self, reader):
        super().__init__()
        self.reader = reader
        d = reader.backbone.config['width']
        self.initial = nn.Linear(d * 2 + 1, d)
        self.cell = nn.GRUCell(d * 2, d)
        self.query = nn.Linear(d, d, bias=False)
        self.key = nn.Linear(d, d, bias=False)
        self.read_prior_strength = nn.Parameter(torch.tensor(1.0))
        self.fusion = nn.Sequential(nn.Linear(d * 2, d), nn.Tanh())
        self.vocabulary = nn.Linear(d, reader.backbone.config['vocab'])
        self.copy_gate = nn.Linear(d * 3, 1)

    def encode(self, ids, lengths, source_mask, lexical):
        # One source pass, reused throughout the complete answer.
        h = self.reader.backbone.encode(ids)
        start, end, absent = self.reader.readout(h, lengths, source_mask, lexical)
        query = h[torch.arange(len(h), device=h.device), lengths - 1]
        start_prob, end_prob = start.softmax(-1), end.softmax(-1)
        # Soft probability that a token lies inside the answer interval.
        prior = start_prob.cumsum(-1) * end_prob.flip(-1).cumsum(-1).flip(-1)
        prior = prior * source_mask
        evidence = (h * (prior / prior.sum(-1, keepdim=True).clamp_min(1e-8))[..., None]).sum(1)
        state = self.initial(torch.cat((query, evidence, absent.sigmoid()[:, None]), -1)).tanh()
        return dict(h=h, keys=self.key(h), ids=ids, mask=source_mask,
                    prior=prior, state=state, start=start, end=end, absent=absent)

    def step(self, previous, state, memory):
        embedding = self.reader.backbone.embedding(previous)
        attention_logits = (memory['keys'] * self.query(state)[:, None]).sum(-1) / math.sqrt(state.shape[-1])
        attention_logits = attention_logits + self.read_prior_strength * memory['prior'].clamp_min(1e-8).log()
        attention = attention_logits.masked_fill(~memory['mask'], -torch.inf).softmax(-1)
        evidence = (attention[..., None] * memory['h']).sum(1)
        state = self.cell(torch.cat((embedding, evidence), -1), state)
        generated = self.vocabulary(self.fusion(torch.cat((state, evidence), -1))).softmax(-1)
        copied = torch.zeros_like(generated).scatter_add(1, memory['ids'], attention)
        gate = self.copy_gate(torch.cat((state, evidence, embedding), -1)).sigmoid()
        probabilities = (1 - gate) * generated + gate * copied
        return probabilities.clamp_min(1e-12).log(), state, gate

    def teacher_force(self, memory, targets, bos, sequence_mean=False):
        state = memory['state']
        previous = torch.full((len(targets),), bos, device=targets.device, dtype=torch.long)
        losses = []
        for position in range(targets.shape[1]):
            log_probs, state, _ = self.step(previous, state, memory)
            gold = targets[:, position]
            losses.append(F.nll_loss(log_probs, gold, ignore_index=-100, reduction='none'))
            previous = gold.clamp_min(0)
        losses = torch.stack(losses, dim=1)
        if sequence_mean:
            return (losses.sum(1) / (targets != -100).sum(1).clamp_min(1)).mean()
        return losses.sum() / (targets != -100).sum().clamp_min(1)


def batch_sources(model, tokenizer, rows):
    items = [encode_question(tokenizer, r['context'], r['question'], r.get('answer_span'),
                             max_context=model.reader.backbone.config['context'],
                             with_lexical=True, lemma_matrix=getattr(model.reader, 'lemma_matrix', None)) for r in rows]
    device = next(model.parameters()).device
    lengths = torch.tensor([len(r['ids']) for r in items], device=device)
    width = int(lengths.max())
    ids = torch.full((len(items), width), tokenizer.token_to_id('[PAD]'), dtype=torch.long, device=device)
    mask = torch.zeros_like(ids, dtype=torch.bool)
    lexical = torch.zeros(len(items), width, 4, device=device)
    for i, item in enumerate(items):
        n = len(item['ids'])
        ids[i, :n] = torch.tensor(item['ids'], device=device)
        mask[i, :n] = torch.tensor(item['mask'], device=device)
        lexical[i, :n] = torch.tensor(item['lexical'], device=device)
    memory=model.encode(ids, lengths, mask, lexical)
    if hasattr(model,'attach_encoder_memory'):
        memory=model.attach_encoder_memory(memory,rows)
    return memory, items


@torch.inference_mode()
def answer_source(model, tokenizer, context, question, max_tokens=96):
    if type(max_tokens) is not int or max_tokens < 1:
        raise ValueError('Positive integer output budget required')
    model.eval()
    memory, _ = batch_sources(model, tokenizer, [dict(context=context, question=question)])
    state = memory['state']
    previous = torch.tensor([tokenizer.token_to_id('[ASSISTANT]')], device=state.device)
    tokens, gates = [], []
    for _ in range(max_tokens):
        log_probs, state, gate = model.step(previous, state, memory)
        previous = log_probs.argmax(-1)
        gates.append(float(gate[0, 0]))
        if int(previous[0]) == tokenizer.token_to_id('[EOS]'):
            return dict(text=tokenizer.decode(tokens).strip(), termination='model_eos',
                        absence_probability=float(memory['absent'].sigmoid()[0]), copy_gate_mean=sum(gates)/len(gates))
        tokens.append(int(previous[0]))
    return dict(text=tokenizer.decode(tokens).strip(), termination='token_budget',
                absence_probability=float(memory['absent'].sigmoid()[0]), copy_gate_mean=sum(gates)/len(gates))


def load_evidence_generator(path):
    """Restore the same learned path used for training; no output handlers."""
    import hashlib
    from pathlib import Path
    from tokenizers import Tokenizer
    from native_generator import Generator
    from neural_span_reader import NeuralSpanReader, FrozenLemmaMatrix
    cp = torch.load(path, map_location='cpu', weights_only=True)
    if cp.get('format') == 'tsi_integrated_evidence_v1':
        from integrated_evidence_model import restore_integrated
        return restore_integrated(cp)
    if cp.get('format') != 'tsi_evidence_generator_v1':
        raise ValueError('Unsupported evidence generator checkpoint')
    cfg = cp['reader_config']
    reader = NeuralSpanReader(Generator(**cfg['config']),
                              bidirectional=cfg.get('bidirectional', False),
                              lexical_matrix=cfg.get('lexical_matrix', False))
    if cfg.get('lemma_features'):
        root = Path(__file__).resolve().parent
        lexicon = (root / cfg['lexicon_relative_path']).resolve()
        if not lexicon.is_relative_to(root) or hashlib.sha256(lexicon.read_bytes()).hexdigest() != cfg['lexicon_sha256']:
            raise ValueError('Morphology resource mismatch')
        reader.lemma_matrix = FrozenLemmaMatrix(lexicon)
    model = EvidenceGenerator(reader)
    model.load_state_dict(cp['weights'], strict=True)
    return model.eval(), Tokenizer.from_str(cfg['tokenizer_json'])
