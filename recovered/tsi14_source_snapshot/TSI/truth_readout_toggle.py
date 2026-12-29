from pathlib import Path
import argparse,json,os
parser=argparse.ArgumentParser();group=parser.add_mutually_exclusive_group(required=True);group.add_argument('--enable',action='store_true');group.add_argument('--disable',action='store_true');args=parser.parse_args()
path=Path(__file__).resolve().parent/'artifacts/truth_readout/model.json'
record=json.loads(path.read_text(encoding='utf-8'));record['enabled']=args.enable
temporary=path.with_suffix('.json.tmp');temporary.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8');os.replace(temporary,path)
print('Nowy odczyt F/U: '+('WLACZONY' if args.enable else 'WYLACZONY')+'. Zmiana zadziala przy kolejnym pytaniu.')
