"""Run raw learned copying from a verified local checkpoint."""
import argparse
import json
from pathlib import Path
import torch
from .dictionary_read import current_run


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('text');parser.add_argument('--run')
    parser.add_argument('--task',choices=['copy','field','auto','logic','compose','compose_lemmas','read_statement','compose_text','compose_context','ask_context','context_command','courtesy','application'],default='auto')
    parser.add_argument('--language',choices=['pl','en'],default='pl')
    args=parser.parse_args()
    run=args.run or current_run()
    if Path(run).name!=run:raise ValueError('Invalid run name')
    torch.set_num_threads(2)
    from .runtime import load_runtime
    runtime=load_runtime(args.run)
    result=runtime.answer(args.text,task=args.task,language=args.language,max_tokens=min(80,len(args.text.encode('utf-8'))+6))
    print(json.dumps(dict(input=args.text,**result),ensure_ascii=False))


if __name__=='__main__':main()
