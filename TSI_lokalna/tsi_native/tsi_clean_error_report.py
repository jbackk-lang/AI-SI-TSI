"""Count wrongly chosen truth values, not merely total minus correct."""
import argparse,json,re,time
from pathlib import Path

W=Path(__file__).resolve().parent
VALUES=('T','F','U')

def analyse(outputs):
    chosen={v:0 for v in VALUES};wrong={v:0 for v in VALUES};correct={v:0 for v in VALUES}
    confusion={expected:{value:0 for value in VALUES} for expected in VALUES}
    invalid=0;unfinished=0
    required={v:0 for v in VALUES};missed={v:0 for v in VALUES}
    for row in outputs:
        expected=row['answer'];value=row['text']
        if expected not in VALUES:raise ValueError('This report applies to T/F/U answers')
        required[expected]+=1
        if value!=expected:missed[expected]+=1
        if value not in VALUES:invalid+=1;continue
        chosen[value]+=1;confusion[expected][value]+=1
        if value!=expected:wrong[value]+=1
        elif row['termination']=='model_eos':correct[value]+=1
        else:unfinished+=1
    return dict(chosen_counts=chosen,wrong_parameter_counts=wrong,correct_parameter_counts=correct,
                required_counts=required,missed_expected_counts=missed,
                absent_choices=[v for v in VALUES if required[v]>0 and chosen[v]==0],
                expected_to_chosen=confusion,invalid_replies=invalid,
                correct_value_but_unfinished=unfinished,total=len(outputs))

def safe(value):
    text=re.sub(r'[\x00-\x1f\x7f]',' ',str(value)).strip() or '(pusta odpowiedź)'
    for old,new in (('&','&amp;'),('<','&lt;'),('>','&gt;'),('\\','\\\\'),('|','\\|'),('~','\\~'),('`','\\`')):text=text.replace(old,new)
    return text

def render(run):
    folder=(W/run).resolve();assert folder.parent==W
    path=folder/'foundation-assessment.json'
    if not path.exists():return None
    data=json.loads(path.read_text(encoding='utf-8'));outputs=data['outputs'];metrics=analyse(outputs)
    curriculum=json.loads((folder/'curriculum.json').read_text(encoding='utf-8'))
    inputs={r['id']:r.get('input',r.get('text','')) for rows in curriculum.values() for r in rows}
    lines=[f"# Błędnie wybrane wartości — krok {data['step']}",'',
           '| Wartość | Wymagana | Podana | Podana błędnie | Pominięta, gdy była wymagana |',
           '|---|---:|---:|---:|---:|']
    for value in VALUES:lines.append(f"| {value} | {metrics['required_counts'][value]} | {metrics['chosen_counts'][value]} | {metrics['wrong_parameter_counts'][value]} | {metrics['missed_expected_counts'][value]} |")
    lines+=['','Zero błędnych wyborów przy zerowej liczbie wyborów nie oznacza opanowania wartości.','',
            '| Powinno być → / podano ↓ | T | F | U |','|---|---:|---:|---:|']
    for chosen in VALUES:lines.append('| '+chosen+' | '+' | '.join(str(metrics['expected_to_chosen'][expected][chosen]) for expected in VALUES)+' |')
    lines+=['','## Odpowiedzi','', '| Zadanie | Odpowiedź TSI | Poprawna wartość |','|---|---|---|']
    for row in outputs:
        ok=row['text']==row['answer'] and row['termination']=='model_eos'
        actual=safe(row['text'])
        if not ok:actual='~~'+actual+'~~'
        lines.append('| '+safe(inputs.get(row['id'],row['id']))+' | '+actual+' | **'+row['answer']+'** |')
    report=dict(step=data['step'],**metrics)
    for name,text in [('bledne-wartosci.json',json.dumps(report,ensure_ascii=False,indent=2)),('ODPOWIEDZI_Z_BLEDAMI.md','\n'.join(lines)+'\n')]:
        temporary=folder/(name+'.tmp');temporary.write_text(text,encoding='utf-8');temporary.replace(folder/name)
    return report

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--run',required=True);parser.add_argument('--watch',action='store_true');args=parser.parse_args()
    assert re.fullmatch('[a-z0-9-]+',args.run)
    last=None
    while True:
        try:
            report=render(args.run)
            if report is not None and report['step']!=last:
                print(json.dumps(report,ensure_ascii=False),flush=True);last=report['step']
        except (json.JSONDecodeError,PermissionError):pass
        if not args.watch:break
        state=json.loads((W/'CIAGLY_TRENING_TSI.json').read_text(encoding='utf-8'))
        if state['current_run']!=args.run or (W/args.run/'result.json').exists():break
        time.sleep(2)
