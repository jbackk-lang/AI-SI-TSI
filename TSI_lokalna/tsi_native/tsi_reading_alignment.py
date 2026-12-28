"""Training-only alignment lesson for copying bytes from the question.

Targets identify source positions, never provide inference-time output tokens.
Only used for explicit word-readout lessons, not meaning or logic tasks.
"""
import torch


class ReadingAlignment:
    def __init__(self, attention):
        self.attention = attention
        self.weights = None
        self.handles = []

    def __enter__(self):
        def before(module, args, kwargs):
            kwargs['need_weights'] = True
            kwargs['average_attn_weights'] = False
            return args, kwargs

        def after(module, args, output):
            self.weights = output[1]

        self.handles = [
            self.attention.register_forward_pre_hook(before, with_kwargs=True),
            self.attention.register_forward_hook(after),
        ]
        return self

    def __exit__(self, *exc):
        for handle in self.handles:
            handle.remove()
        self.handles = []

    def loss(self, source, target, question_prefix, ignore_index=-100):
        if self.weights is None:
            raise RuntimeError('No differentiable reading attention was captured')
        if source.shape[0] != target.shape[0]:
            raise ValueError('Mismatched lesson batch')
        terms = []
        start = 1 + len(question_prefix)  # BOS precedes prepared source.
        for row in range(source.shape[0]):
            length = int((target[row] != ignore_index).sum()) - 1  # Exclude EOS.
            if length < 1 or not torch.equal(source[row, 1:start], source.new_tensor(question_prefix)):
                raise ValueError('Expected lexical question prefix')
            if not torch.equal(source[row, start:start+length], target[row, :length]):
                raise ValueError('Alignment requires a literal readout lesson')
            steps = torch.arange(length, device=source.device)
            probabilities = self.weights[row, :, steps, start+steps]
            terms.append(-probabilities.clamp_min(1e-9).log().mean())
        return torch.stack(terms).mean()

    def loss_at_positions(self,source,target,positions,ignore_index=-100):
        """Explicit source-field spans, for literal reading of retrieved words."""
        if self.weights is None or len(positions)!=len(source):
            raise ValueError('Missing aligned source fields')
        terms=[]
        for row,indices in enumerate(positions):
            length=int((target[row]!=ignore_index).sum())-1
            if len(indices)!=length or not indices or min(indices)<0 or max(indices)>=source.shape[1]:
                raise ValueError('Invalid word-field coordinates')
            indices=torch.tensor(indices,device=source.device)
            if not torch.equal(source[row,indices],target[row,:length]):
                raise ValueError('Word-field bytes differ from the literal lesson target')
            steps=torch.arange(length,device=source.device)
            probability=self.weights[row,:,steps,indices]
            terms.append(-probability.clamp_min(1e-9).log().mean())
        return torch.stack(terms).mean()
