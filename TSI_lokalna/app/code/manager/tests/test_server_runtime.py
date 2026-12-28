import importlib.util
import os
from pathlib import Path
from types import SimpleNamespace
import pytest

@pytest.fixture
def server_module():
    root=Path(os.environ.get('TSI_APP_ROOT',str(Path(__file__).resolve().parents[3])))
    spec=importlib.util.spec_from_file_location('tsi_server_runtime_test',root/'dashboard_server.py')
    module=importlib.util.module_from_spec(spec);cwd=Path.cwd()
    try:spec.loader.exec_module(module)
    finally:os.chdir(cwd)
    return module

@pytest.mark.parametrize('model,environment,expected',[('student',None,60),('conversion',None,15),('student','120',120),('conversion','90',90)])
def test_worker_budget(server_module,monkeypatch,model,environment,expected):
    if environment is None:monkeypatch.delenv('TSI_WORKER_TIMEOUT',raising=False)
    else:monkeypatch.setenv('TSI_WORKER_TIMEOUT',environment)
    captured={}
    def worker(*args,**kwargs):captured.update(kwargs);return SimpleNamespace(stdout='{"status":"ok"}')
    monkeypatch.setattr(server_module.subprocess,'run',worker)
    assert server_module.academic({'task':'relations','model':model})['status']=='ok'
    assert captured['timeout']==expected

def test_exclusive_listener(server_module):
    first=server_module.LocalServer(('127.0.0.1',0),server_module.Handler)
    try:
        with pytest.raises(OSError):server_module.LocalServer(first.server_address,server_module.Handler)
    finally:first.server_close()
