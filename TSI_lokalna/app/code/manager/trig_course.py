import json
from pathlib import Path
from trig_reader import classify,MEANINGS
from trigonometry import run as calculate
ROOT=Path(__file__).parent

def run(request):
    if request.get('action')=='trig_schema':
        r=json.loads((ROOT/'trig_artifacts/report.json').read_text(encoding='utf-8'))
        return {'meanings':MEANINGS,'qualified':r['qualified'],'dev_correct':r['dev']['correct'],'dev_n':r['dev']['n'],'reserved_correct':r['reserved']['correct'],'reserved_n':r['reserved']['n']}
    if request.get('action')=='trig_describe':return classify(request.get('text',''))
    return calculate(request)
