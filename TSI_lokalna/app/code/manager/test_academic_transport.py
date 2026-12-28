"""Regression: Windows worker output must remain ASCII JSON for UTF-8 decoding."""
import importlib.util
import os
from pathlib import Path
import pytest

@pytest.mark.parametrize('payload,expected',[
    ({'task':'integral','expression':'x^2','mode':'definite','lower':'0','upper':'3'},'9'),
    ({'task':'matrix','a':[[1,2],[3,4]],'operation':'det'},'-2'),
    ({'task':'logic','operator':'AND','left':'F','right':'U'},'F'),
])
def test_worker_encoding(payload,expected):
    root=Path(os.environ['TSI_STORY_ADAPTER']).parents[2]
    spec=importlib.util.spec_from_file_location('tsi_academic_server_test',root/'dashboard_server.py')
    module=importlib.util.module_from_spec(spec)
    cwd=Path.cwd()
    try:
        spec.loader.exec_module(module)
        result=module.academic(payload)
    finally:os.chdir(cwd)
    assert result['status']=='ok' and result['result']==expected
