from pathlib import Path
import json,importlib.util
def load(root):
 config=json.loads((Path(root)/'tsi_math_service.json').read_text(encoding='utf-8'))
 service=(Path(root)/config['root']).resolve()
 spec=importlib.util.spec_from_file_location('tsi_integrated_math_client',service/'client.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
 return module.MathService(service)
