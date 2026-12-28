"""Load the archived trained model using the surrounding local TSI project."""
from pathlib import Path
import sys
import torch

def load_model(path=None,device='auto'):
    code=Path(__file__).resolve().parent
    for folder in (code,code.parents[2]):
        if str(folder) not in sys.path:sys.path.insert(0,str(folder))
    from question_matrix_dual import restore_question_matrix
    checkpoint=Path(path) if path else code.parent/'artifacts/model.pt'
    model=restore_question_matrix(torch.load(checkpoint,map_location='cpu',weights_only=True))
    if device=='auto':device='cuda' if torch.cuda.is_available() else ('mps' if hasattr(torch.backends,'mps') and torch.backends.mps.is_available() else 'cpu')
    return model.to(device).eval()
