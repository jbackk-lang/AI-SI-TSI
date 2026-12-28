"""Resolve legacy artifact references locally, retaining checkpoint checksums."""
from pathlib import Path
import hashlib

def artifact_path(recorded,expected_sha,root=None):
    root=Path(root) if root is not None else Path(__file__).resolve().parent
    text=str(recorded).replace('\\','/')
    tail=text.split('/artifacts/',1)[1] if '/artifacts/' in text else text[len('artifacts/'):] if text.startswith('artifacts/') else None
    if tail is not None:
        candidate=(root/'artifacts'/tail).resolve()
        if candidate.is_relative_to((root/'artifacts').resolve()) and candidate.is_file() and hashlib.sha256(candidate.read_bytes()).hexdigest()==expected_sha:
            return candidate
    original=Path(recorded)
    if not original.is_file() or hashlib.sha256(original.read_bytes()).hexdigest()!=expected_sha:
        raise ValueError('Missing artifact or checksum mismatch: '+str(recorded))
    return original
