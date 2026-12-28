"""Explicit module-assisted runtime; raw decoder evaluation stays unchanged."""
from learned_logic_kernel import LogicOperatorJoint
from learned_logic_reader import read_logic_request

class IntegratedLogicRuntime:
    def __init__(self, raw_runtime, weights):
        self.raw_runtime = raw_runtime
        self.logic = LogicOperatorJoint().eval()
        self.logic.load_state_dict(weights, strict=True)
        self.logic.requires_grad_(False)

    def answer(self, text, **kwargs):
        request = read_logic_request(text)
        if request is None:
            return {**self.raw_runtime.answer(text, **kwargs), 'answer_path': 'raw_decoder'}
        try:
            if request['status'] != 'ready':
                raise ValueError(request['error'])
            result = self.logic.answer_logic(request['expression'])
        except ValueError as error:
            return {'text': '', 'status': 'needs_clarification', 'error': str(error),
                    'ended_with_eos': False, 'answer_path': 'learned_logic'}
        return {**result, 'status': 'solved', 'ended_with_eos': True,
                'truncated': False, 'answer_path': 'learned_logic',
                'expression': request['expression'], 'expression_span': request['span']}
