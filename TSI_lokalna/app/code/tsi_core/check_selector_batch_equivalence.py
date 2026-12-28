from pathlib import Path
import torch,json
from language_selector import LanguageSelector
ROOT=Path(__file__).parent;torch.set_num_threads(1);rows=json.loads((ROOT/'artifacts/selector_quality_validation_frozen.json').read_text(encoding='utf-8'));texts=[x['instruction'] for x in rows[::59]][:32];model=LanguageSelector.from_checkpoint(ROOT/'artifacts/selector_class_balance/balanced_selection/step_400.pt');single=[model.interpret(t) for t in texts];batched=model.interpret_batch(texts);report=dict(cases=len(texts),equal=single==batched,scope='Batch vs singleton inference on mixed lengths/operators/contexts, not task accuracy');assert report['equal'];(ROOT.parents[1]/'outputs/TSI_SELEKTOR_GRUPOWANIE_KONTROLA.json').write_text(json.dumps(report),encoding='utf-8');print(report,flush=True)
