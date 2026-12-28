from pathlib import Path
import sys,torch
def load_model(path=None,device="auto"):
    code=Path(__file__).resolve().parent
    for folder in (code,code.parents[2]):
        if str(folder) not in sys.path:sys.path.insert(0,str(folder))
    from joint_core import restore_joint
    from single_definition_core import restore_single
    cp=torch.load(Path(path) if path else code.parent/"artifacts/model.pt",map_location="cpu",weights_only=True)
    model=(restore_single if cp["format"]=="tsi_single_definition_core_v1" else restore_joint)(cp)
    if device=="auto":device="cuda" if torch.cuda.is_available() else ("mps" if hasattr(torch.backends,"mps") and torch.backends.mps.is_available() else "cpu")
    return model.to(device).eval()
