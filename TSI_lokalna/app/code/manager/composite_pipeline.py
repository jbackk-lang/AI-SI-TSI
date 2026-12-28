"""Run predeclared selection, evaluation and strict verification sequentially."""
from full_coverage import *
import subprocess

def main():
 dest=OUT/'composite_pipeline';dest.mkdir(parents=True,exist_ok=True)
 steps=['composite_selection.py','evaluate_composite.py']
 for name in steps:
  save_json(dest/'progress.json',dict(status='running',step=name))
  completed=subprocess.run([sys.executable,'-B',str(HERE/name)],cwd=HERE)
  if completed.returncode:
   save_json(dest/'progress.json',dict(status='stopped',step=name,returncode=completed.returncode));return
 import verify_polish_residual
 save_json(dest/'progress.json',dict(status='running',step='strict_end_to_end_verification'))
 verify_polish_residual.main(HERE/'composite_selection_artifacts',OUT/'composite_selection',model_kind='composite_residual')
 save_json(dest/'progress.json',dict(status='completed',decision=json.loads((OUT/'composite_selection/promotion_decision.json').read_text(encoding='utf-8'))))

if __name__=='__main__':main()
