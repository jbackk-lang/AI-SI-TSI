"""Jointly trained native decoder, source selector and token pointer."""
import torch
from torch import nn
from torch.nn import functional as F

class JointSource(nn.Module):
    def __init__(self, base):
        super().__init__()
        self.base = base
        width = base.config['width']
        self.query = nn.Linear(width, width, bias=False)
        self.key = nn.Linear(width, width, bias=False)
        self.select_query = nn.Linear(width, width, bias=False)
        self.select_key = nn.Linear(width, width, bias=False)
        self.none = nn.Linear(width, 1)
        self.gate = nn.Linear(width, 1)
        self.width = width
    def represent(self, tokens, prefixes, groups):
        hidden = self.base.encode(tokens)
        return self.base.output(hidden), hidden

    def forward(self, tokens, prefixes, groups, trace=False):
        # groups[b,j] is the source of token j+1; zero means not source text.
        logits, h = self.represent(tokens, prefixes, groups)
        b, n, _ = h.shape
        query = h[torch.arange(b, device=h.device), prefixes - 1]
        present = torch.stack([(groups == i).any(-1) for i in (1, 2)], -1)
        pooled = []
        for i in (1, 2):
            mask = (groups == i).to(h.dtype)
            pooled.append((h * mask[:, :, None]).sum(1) / mask.sum(1).clamp_min(1)[:, None])
        pooled = torch.stack(pooled, 1)
        select = (self.select_query(query)[:, None] * self.select_key(pooled)).sum(-1) / self.width ** .5
        select = select.masked_fill(~present, -1e4)
        selection = torch.cat((self.none(query), select), -1)
        probabilities = selection.softmax(-1)
        prior = probabilities.gather(1, groups)
        scores = self.query(h) @ self.key(h).transpose(-1, -2) / self.width ** .5
        scores = scores + prior.clamp_min(1e-9).log()[:, None]
        scores = scores.masked_fill((groups == 0)[:, None], -1e4)
        attention = scores.softmax(-1)
        copy = torch.zeros_like(logits)
        values = torch.cat((tokens[:, 1:], tokens[:, -1:]), 1)
        copy.scatter_add_(2, values[:, None].expand(-1, n, -1), attention)
        copy_weight = self.gate(h).sigmoid() * (1 - probabilities[:, :1, None])
        copy_weight = copy_weight * present.any(-1)[:, None, None]
        distribution = (1 - copy_weight) * logits.softmax(-1) + copy_weight * copy
        result = distribution.clamp_min(1e-12).log()
        if trace:
            index = int(result[0, -1].argmax())
            native_part = float(((1-copy_weight) * logits.softmax(-1))[0, -1, index])
            copy_part = float((copy_weight * copy)[0, -1, index])
            eligible = (values[0] == index) & (groups[0] > 0)
            positions = torch.where(eligible)[0]
            source = None
            if len(positions):
                position = int(positions[attention[0, -1, positions].argmax()])
                source = {'key_position': position, 'value_position': position+1, 'source_id': int(groups[0, position])}
            return result, selection, {'next_token_id': index, 'generator_probability_part': native_part, 'copy_probability_part': copy_part, 'copied_from': source, 'selected_source': int(selection[0].argmax())}
        return result, selection
