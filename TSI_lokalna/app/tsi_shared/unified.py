"""Additive H512/evidence network. Parents remain frozen during bridge training."""
import torch
from torch import nn


class UnifiedTSI(nn.Module):
    def __init__(self, language, evidence, feedback=False):
        super().__init__()
        self.language = language
        self.evidence = evidence
        self.bridge = nn.Linear(2 * language.expansion_width,
                                evidence.core.config.d_model, bias=False)
        nn.init.zeros_(self.bridge.weight)
        self.feedback = feedback
        self.register_buffer('_encoded_channels', None, persistent=False)
        if feedback:
            self.reader_to_h512 = nn.Linear(evidence.core.config.d_model, 96)
            self.h512_readout = nn.Linear(2 * language.expansion_width, 4, bias=False)
            nn.init.zeros_(self.h512_readout.weight)
        for module in (language, evidence):
            for parameter in module.parameters():
                parameter.requires_grad_(False)

    def language_channels(self):
        # Channel meaning is supplied by the typed reader, not guessed from prose.
        if self._encoded_channels is None:
            # Device-aware equivalent of the frozen word encoder; no answer cache.
            try:
                from .fused_native.network import VOCAB
            except ImportError:
                from network import VOCAB
            words=['entity','relation','positive','negative']
            device=next(self.language.parameters()).device
            lengths=torch.tensor([len(w) for w in words])
            tokens=torch.zeros(4,int(lengths.max()),dtype=torch.long,device=device)
            for i,word in enumerate(words):
                tokens[i,:len(word)]=torch.tensor([VOCAB[c] for c in word],device=device)
            with torch.no_grad():
                base=self.language.memory.names(tokens)
                packed=nn.utils.rnn.pack_padded_sequence(self.language.lexical_characters(tokens),lengths,batch_first=True,enforce_sorted=False)
                _,h=self.language.lexical_encoder(packed)
                residual=self.language.lexical_projection(torch.cat([h[-2],h[-1]],-1))
                self._encoded_channels=(base+residual).detach()
        _, hidden = self.language.expansion_context(self._encoded_channels.unsqueeze(1))
        return torch.cat([hidden[-2], hidden[-1]], -1)

    @property
    def matrix_schema(self):
        return self.evidence.matrix_schema

    @property
    def core(self):
        return self.evidence.core

    def forward(self, matrix, padding=None, bridge=True):
        if matrix.ndim != 3 or matrix.shape[-1] != 4:
            raise ValueError('Expected batch x facts x four typed channels')
        if not torch.isfinite(matrix).all():
            raise ValueError('Nonfinite matrix')
        if padding is None:
            padding = matrix.abs().sum(-1).eq(0)
        x = self.evidence.input(matrix)
        if bridge:
            channels = self.language_channels()
            residual = self.bridge(matrix @ channels)
            # Bounded residual preserves the original path and limits disturbance.
            x = x + .05 * torch.tanh(residual)
        x = torch.cat([self.evidence.query.expand(len(matrix), -1, -1), x], 1)
        mask = torch.cat([torch.zeros(len(matrix), 1, dtype=torch.bool,
                                     device=matrix.device), padding], 1)
        out = self.evidence.core(x, padding_mask=mask, trace=False)
        out['logits'] = self.evidence.head(out['h'][:, 0])
        out['evidence_logits'] = self.evidence.reason_head(out['h'][:, 0])
        if self.feedback and bridge:
            # Query summary activates the actual retained H512 recurrent layer.
            feedback = self.reader_to_h512(out['h'][:, :1])
            _, hidden = self.language.expansion_context(feedback)
            h512 = torch.cat([hidden[-2], hidden[-1]], -1)
            out['evidence_logits'] = out['evidence_logits'] + .05 * torch.tanh(self.h512_readout(h512))
            out['h512_feedback'] = h512
        return out


def restore(checkpoint):
    try:
        from .fused_native.network import TSINetwork
        from .fused_native.word_vector_geometry_core import WordVectorGeometryCore
        from .evidence_model import EvidenceReader
        from .timdr_transformer import Config
    except ImportError:
        from network import TSINetwork
        from word_vector_geometry_core import WordVectorGeometryCore
        from tsi_shared.evidence_model import EvidenceReader
        from tsi_shared.timdr_transformer import Config
    c = checkpoint['construction']
    memory = TSINetwork(**c['memory'])
    language = WordVectorGeometryCore(memory, c['expansion_width'])
    evidence = EvidenceReader(Config(**c['evidence']), c['schema'])
    model = UnifiedTSI(language, evidence, c.get('feedback', False))
    model.load_state_dict(checkpoint['weights'], strict=True)
    return model.eval()
