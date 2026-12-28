from pathlib import Path
import os,sys,json,argparse
ROOT=Path(__file__).resolve().parent
os.chdir(ROOT);sys.path.insert(0,str(ROOT/'code/manager'))
from runtime import ExperimentalManager
from trial import save_json
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('request');p.add_argument('--output-directory',default='runtime/last_task');a=p.parse_args()
 result=ExperimentalManager().run(json.loads(Path(a.request).read_text(encoding='utf-8-sig')),a.output_directory)
 save_json(Path(a.output_directory)/'manager_result.json',result);print(json.dumps(result,ensure_ascii=False))
