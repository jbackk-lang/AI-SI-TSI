import evaluate_polish_residual as evaluation
from full_coverage import *

if __name__=='__main__':
 evaluation.RUN=HERE/'composite_selection_artifacts';evaluation.DEST=OUT/'composite_selection'
 selection=json.loads((evaluation.DEST/'selection.json').read_text(encoding='utf-8'))
 if selection['gamma']==0:raise RuntimeError('No learned correction selected; no need to reopen final benchmark')
 save_json(evaluation.DEST/'report.json',selection)
 evaluation.main(model_kind='composite_residual')
