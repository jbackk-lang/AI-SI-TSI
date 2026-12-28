"""Resolve only declared package-local paths, including after moving the folder."""
import json,os,runpy,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def relocate(relative=False):
    grouped={}
    for entry in json.loads((ROOT/'PORTABLE_PATHS.json').read_text(encoding='utf-8')):
        file=ROOT/entry['file'];target=(ROOT/entry['target']).resolve()
        if not file.resolve().is_relative_to(ROOT) or not target.is_relative_to(ROOT):raise ValueError('Invalid portable path')
        value=entry['target'] if relative else str(target)
        document=grouped.setdefault(file,json.loads(file.read_text(encoding='utf-8')))
        node=document
        for key in entry['pointer'][:-1]:node=node[key]
        node[entry['pointer'][-1]]=value
    for file,document in grouped.items():file.write_text(json.dumps(document,ensure_ascii=False,indent=2),encoding='utf-8')

def main():
    if '--restore-relative' in sys.argv:relocate(True);return
    relocate();os.environ['PYTHONNOUSERSITE']='1'
    if '--classroom' in sys.argv:
        sys.argv.remove('--classroom');sys.path.insert(0,str(ROOT/'app'));os.chdir(ROOT/'app')
        sys.argv[0]=str(ROOT/'app/classroom_server.py');runpy.run_path(sys.argv[0],run_name='__main__')
    else:
        sys.argv[0]=str(ROOT/'portable_launcher.py');runpy.run_path(sys.argv[0],run_name='__main__')
if __name__=='__main__':main()
