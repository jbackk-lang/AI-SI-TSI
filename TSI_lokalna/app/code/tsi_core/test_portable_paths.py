import hashlib
import pytest
from portable_paths import artifact_path

def test_relocated(tmp_path):
 local=tmp_path/'artifacts/best/model.pt';local.parent.mkdir(parents=True);local.write_bytes(b'unchanged model')
 digest=hashlib.sha256(local.read_bytes()).hexdigest()
 assert artifact_path(r'Z:\old machine\artifacts\best\model.pt',digest,tmp_path)==local

def test_reject_changed(tmp_path):
 local=tmp_path/'artifacts/model.pt';local.parent.mkdir();local.write_bytes(b'changed')
 with pytest.raises(ValueError):artifact_path(r'Z:\old\artifacts\model.pt','0'*64,tmp_path)

def test_no_escape(tmp_path):
 local=tmp_path/'outside.pt';local.write_bytes(b'outside');digest=hashlib.sha256(local.read_bytes()).hexdigest()
 with pytest.raises(ValueError):artifact_path(r'Z:\old\artifacts\..\outside.pt',digest,tmp_path)
