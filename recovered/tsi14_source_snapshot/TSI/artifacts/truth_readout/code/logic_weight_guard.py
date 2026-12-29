"""Keep compiled schema and explicit logic parameters invariant during training."""
import hashlib
import torch


class LogicWeightGuard:
    def __init__(self, model):
        self.model = model
        self.reference = {}
        for name, parameter in model.named_parameters():
            if '.matrix_schema.' in name or name.startswith('logic_'):
                parameter.requires_grad_(False)
                parameter.grad = None
                self.reference[name] = parameter.detach().clone()
        if not self.reference:
            raise ValueError('No explicit schema/logic weights found; refusing empty guard')

    def verify(self):
        parameters = dict(self.model.named_parameters())
        for name, expected in self.reference.items():
            actual = parameters[name]
            if actual.requires_grad or actual.grad is not None or not torch.equal(actual, expected):
                raise RuntimeError('Frozen logical/schema parameter changed: ' + name)
        return True

    def manifest(self):
        return {'policy': 'Compiled lexical features, role transitions, requirements and explicit logic modules remain frozen.',
                'parameters': [{'name': name, 'shape': list(value.shape),
                                'sha256': hashlib.sha256(value.cpu().contiguous().numpy().tobytes()).hexdigest()}
                               for name, value in self.reference.items()]}
