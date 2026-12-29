"""Full prompt + retained H512 + role matrix in one additive, trainable module.

The original explicit-fact network is preserved for its original interface.
Language memory is encoded from every prompt token, not four match indicators.
"""
import torch
from torch import nn
try:
    from .joint_source import JointSource
except ImportError:
    from joint_source import JointSource
from pathlib import Path
import re
import unicodedata
from tokenizers import Tokenizer

class FullTextSource(JointSource):
    def __init__(self, base, retained, tokenizer_json=None):
        super().__init__(base)
        self.retained = retained
        for p in retained.parameters():
            p.requires_grad_(False)
        width = base.config['width']
        self.to_h512 = nn.Linear(width, retained.language.expansion_context.input_size)
        self.to_h512_norm = nn.LayerNorm(retained.language.expansion_context.input_size)
        self.from_h512 = nn.Linear(2 * retained.language.expansion_width, width)
        self.memory_norm = nn.LayerNorm(width)
        self.cross_attention = nn.MultiheadAttention(width, 4, batch_first=True)
        schema = retained.evidence.matrix_schema
        from schema_readout import install_schema_readout
        install_schema_readout(schema)
        self.lexical_projection = nn.Linear(schema.input_matrix.embedding_dim + 4, width, bias=False)
        self._tokenizer = Tokenizer.from_str(tokenizer_json) if tokenizer_json else Tokenizer.from_file(str(Path(__file__).parent / 'tokenizer.json'))
        self._lexical_cache = {}
        self._prompt_memory_cache = {}
        self.branch_norms = nn.ModuleList([nn.LayerNorm(width) for _ in range(3)])
        self.branch_logits = nn.Parameter(torch.zeros(3))
        self.output_norm = nn.LayerNorm(width)
        self.ablate_h512 = False
        self.ablate_roles = False
        self.trace = {}

    def train(self, mode=True):
        super().train(mode)
        self.retained.eval()
        if mode:
            self._prompt_memory_cache.clear()
        return self

    def load_state_dict(self, *args, **kwargs):
        self._prompt_memory_cache.clear()
        return super().load_state_dict(*args, **kwargs)

    def check_explicit_facts(self, matrix, padding=None):
        return self.retained(matrix, padding=padding)

    def lexical_features(self, tokens, prefixes):
        schema = self.retained.evidence.matrix_schema
        features = torch.zeros(*tokens.shape, schema.input_matrix.embedding_dim, device=tokens.device)
        hits = []
        for i, length in enumerate(prefixes.tolist()):
            ids = tuple(tokens[i, 2:length-1].tolist())
            cached = self._lexical_cache.get(ids)
            if cached is None:
                # Internal dialogue role IDs are part of the prompt, not output
                # decoration. Dropping them would shift lexical token offsets.
                text = self._tokenizer.decode(list(ids), skip_special_tokens=False)
                encoded = self._tokenizer.encode(text)
                if encoded.ids != list(ids):
                    raise ValueError('Prompt token round trip changed; refusing misaligned lexical matrix')
                indices = torch.zeros(len(ids), dtype=torch.long)
                count = 0
                special_ids = {index for index, token in self._tokenizer.get_added_tokens_decoder().items() if token.special}
                special_spans = [(a, z) for index, (a, z) in zip(encoded.ids, encoded.offsets) if index in special_ids]
                for word in re.finditer(r'\w+', text, flags=re.UNICODE):
                    if any(z > word.start() and a < word.end() for a, z in special_spans):
                        continue
                    key = ''.join(c for c in unicodedata.normalize('NFKD', word[0].casefold().replace('ł','l')) if not unicodedata.combining(c))
                    index = schema.word_ids.get(key, 0)
                    if not index:
                        continue
                    count += 1
                    for j, (a, z) in enumerate(encoded.offsets):
                        if z > word.start() and a < word.end():
                            indices[j] = index
                # Cache identifiers only; vectors are still read from retained matrix weights.
                if len(self._lexical_cache) >= 2048:
                    self._lexical_cache.clear()
                cached = (indices, count)
                self._lexical_cache[ids] = cached
            indices, count = cached
            # Evaluation may populate this cache under inference_mode. Embedding
            # backward needs ordinary indices when training resumes afterwards.
            if torch.is_grad_enabled() and torch.is_inference(indices):
                indices = indices.clone()
            features[i, 2:length-1] = schema.input_matrix(indices.to(tokens.device))
            hits.append(count)
        return features, hits

    def represent(self, tokens, prefixes, groups):
        if tokens.ndim != 2 or groups.shape != tokens.shape or prefixes.shape != (tokens.shape[0],):
            raise ValueError('Expected tokens/groups BxT and one prompt length per row')
        if not bool(((prefixes >= 3) & (prefixes <= tokens.shape[1])).all()):
            raise ValueError('Invalid full prompt boundary')
        if not bool(((groups >= 0) & (groups <= 2)).all()):
            raise ValueError('This source-selector version supports S1 and S2')
        future = torch.arange(tokens.shape[1], device=tokens.device)[None] >= prefixes[:, None]-1
        if bool((groups.masked_select(future) != 0).any()):
            raise ValueError('Answer tokens must not be source-copy keys')
        native = self.base.encode(tokens)
        b, n, _ = native.shape
        positions = torch.arange(n, device=tokens.device)[None]
        # Actual token roles, not the pointer's next-token key roles.
        roles = torch.cat((torch.zeros_like(groups[:, :1]), groups[:, :-1]), 1)
        roles = torch.where(positions >= prefixes[:, None], 3, roles)
        lexical, lexical_hits = self.lexical_features(tokens, prefixes)
        matrix = self.lexical_projection(torch.cat((lexical, torch.nn.functional.one_hot(roles, 4).to(native.dtype)), -1))
        prompt_length = int(prefixes.max())
        padding = torch.arange(prompt_length, device=tokens.device)[None] >= prefixes[:, None]
        cache_key = None
        if not self.training and not torch.is_grad_enabled():
            # Memory depends on prefix roles and parameter values, including after
            # load_state_dict/optimizer updates. Cache complete batches as well.
            versions = tuple((name, parameter._version) for name, parameter in self.named_parameters())
            boundaries = tuple(prefixes.tolist())
            prompt_ids = tuple(tuple(tokens[row, :length].tolist()) for row, length in enumerate(boundaries))
            prompt_groups = tuple(tuple(groups[row, :length].tolist()) for row, length in enumerate(boundaries))
            cache_key = (str(tokens.device), str(native.dtype), boundaries, prompt_ids, prompt_groups, versions)
        memory = self._prompt_memory_cache.get(cache_key) if cache_key is not None else None
        if memory is None:
            to_memory = self.to_h512_norm(self.to_h512(native[:, :prompt_length] + matrix[:, :prompt_length]))
            packed = nn.utils.rnn.pack_padded_sequence(to_memory, prefixes.cpu(), batch_first=True, enforce_sorted=False)
            states, _ = self.retained.language.expansion_context(packed)
            states, _ = nn.utils.rnn.pad_packed_sequence(states, batch_first=True, total_length=prompt_length)
            memory = self.memory_norm(self.from_h512(states))
            if cache_key is not None:
                if len(self._prompt_memory_cache) >= 16:
                    self._prompt_memory_cache.clear()
                self._prompt_memory_cache[cache_key] = memory
        recalled, _ = self.cross_attention(native, memory, memory, key_padding_mask=padding, need_weights=False)
        branches = [norm(value) for norm, value in zip(self.branch_norms, (native, recalled, matrix))]
        weights = self.branch_logits.softmax(-1)
        if self.ablate_h512:
            branches[1] = torch.zeros_like(branches[1])
        if self.ablate_roles:
            branches[2] = torch.zeros_like(branches[2])
        fused = self.output_norm(sum(weight * value for weight, value in zip(weights, branches)))
        with torch.no_grad():
            valid = positions < prefixes[:, None]
            self.trace = {
                'prompt_tokens': prefixes.detach().cpu().tolist(),
                'h512_tokens': prefixes.detach().cpu().tolist(),
                'branch_weights': weights.detach().cpu().tolist(),
                'normalized_branch_rms': [float(z[valid].square().mean().sqrt()) for z in branches],
                'weighted_branch_rms': [float((weight * z[valid]).square().mean().sqrt()) for weight, z in zip(weights, branches)],
                'retained_dictionary_word_hits': lexical_hits,
            }
        return self.base.output(fused), fused


def restore_full_text(checkpoint):
    """Restore the summed model, parents and tokenizer from one checkpoint."""
    try:
        from .native_generator import Generator
    except ImportError:
        from native_generator import Generator
    from tsi_shared.unified import restore
    if checkpoint.get('format') != 'tsi_full_text_h512_v1':
        raise ValueError('Unsupported full-text checkpoint')
    old = {key[len('retained.'):]: value for key, value in checkpoint['weights'].items() if key.startswith('retained.')}
    retained = restore({'construction': checkpoint['retained_construction'], 'weights': old})
    model = FullTextSource(Generator(**checkpoint['config']), retained, checkpoint['tokenizer_json'])
    model.load_state_dict(checkpoint['weights'], strict=True)
    return model.eval()
