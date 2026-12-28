"""Local entry point: description -> model -> existing validator."""
from pathlib import Path
import argparse
import json
import sys

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'code/manager'))
from text_model import run_story

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--text',required=True)
    parser.add_argument('--output-directory',default=str(ROOT/'runtime/last_text_problem'))
    args=parser.parse_args()
    out=Path(args.output_directory)
    result=run_story(args.text,out)
    out.mkdir(parents=True,exist_ok=True)
    (out/'text_model_result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))
