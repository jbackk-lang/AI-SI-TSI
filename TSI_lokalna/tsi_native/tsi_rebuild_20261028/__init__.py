"""Fresh TSI foundation, separate from previous training weights."""

def load_runtime(run=None):
    from .runtime import load_runtime as load
    return load(run)
