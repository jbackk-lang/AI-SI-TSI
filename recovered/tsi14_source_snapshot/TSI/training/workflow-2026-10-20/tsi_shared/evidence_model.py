from torch import nn
from .timdr_transformer import MatrixContextReader


class EvidenceReader(MatrixContextReader):
    def __init__(self, config=None):
        super().__init__(config)
        self.reason_head = nn.Linear(self.core.config.d_model, 4)

    def forward(self, matrix, padding=None, trace=False):
        out = super().forward(matrix, padding=padding, trace=trace)
        out['evidence_logits'] = self.reason_head(out['h'][:, 0])
        return out
