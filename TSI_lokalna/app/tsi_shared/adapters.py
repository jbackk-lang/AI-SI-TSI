"""Lazy bindings to existing application specialists. No duplicated weights."""
from datetime import date
from .core import MatrixCore


def academic_handler(slots):
    from academic import run
    if slots['task'] not in ('integral', 'matrix', 'logic', 'audit', 'relations'):
        raise ValueError('Unsupported academic task.')
    if not isinstance(slots['params'], dict):
        raise ValueError('Academic parameters must be an object.')
    return run({**slots['params'], 'task': slots['task']})


def signal_handler(root):
    from signal_analysis import SignalAnalysis
    model = SignalAnalysis(root)
    return lambda slots: model.analyze(slots['values'])


def create_core(*, academic=False, signal_root=None, context_loader=None):
    handlers = {}
    if academic:
        handlers['math.academic'] = academic_handler
    if signal_root is not None:
        handlers['signal.analyze'] = signal_handler(signal_root)
    if context_loader is not None:
        def budget(slots):
            from bridge import budget_task
            context = context_loader(slots['context'])
            return budget_task(context, today=date.fromisoformat(slots['today']),
                               profile=slots['profile'], command=slots['command'])
        handlers['muz.budget'] = budget
    return MatrixCore(handlers)
