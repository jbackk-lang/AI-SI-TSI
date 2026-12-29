from torch import nn
from .timdr_transformer import MatrixContextReader


class EvidenceReader(MatrixContextReader):
    def __init__(self, config=None, schema_config=None):
        super().__init__(config)
        self.reason_head = nn.Linear(self.core.config.d_model, 4)
        if schema_config is not None:
            from .matrix_schema import MatrixLanguageSchema
            self.matrix_schema = MatrixLanguageSchema(schema_config)

    def forward(self, matrix, padding=None, trace=False):
        out = super().forward(matrix, padding=padding, trace=trace)
        out['evidence_logits'] = self.reason_head(out['h'][:, 0])
        return out
