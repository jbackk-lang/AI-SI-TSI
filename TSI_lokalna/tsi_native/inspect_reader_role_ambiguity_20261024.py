from pathlib import Path
import sys,json,importlib.util
W=Path(__file__).resolve().parent;R=W/'reader-mood-disambiguation-20261024-v1'
ROOT=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));sys.path.insert(0,str(ROOT))
from language_service import LanguageService
from polish_matrices import PolishMatrices
from meaning_solver import fold
import case_frame_parser
spec=importlib.util.spec_from_file_location('_reader_ambiguity_candidate',R/'candidate.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);module.rules=case_frame_parser.rules
m=PolishMatrices(ROOT,LanguageService(ROOT));out=[]
for text in ('Piotr daje klucz Ewie.','Klucz Piotrowi daje Ewa.','Ewa daje klucz Piotrowi.'):
    captured=[]
    def trace(frame,event,arg):
        if event=='return' and frame.f_code.co_name=='parse_cases':
            for row in frame.f_locals.get('possible',[]):
                captured.append({k:row[k] for k in ('actor','action','object','recipient','case_assignments')})
        return trace
    sys.settrace(trace)
    try:parsed,reason=module.parse_cases(text,False,fold,m)
    finally:sys.settrace(None)
    out.append(dict(text=text,parsed=parsed,reason=reason,possible=captured))
(R/'ambiguity.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
for row in out:
    print(json.dumps(dict(text=row['text'],possible=[dict(actor=r['actor'],object=r['object'],recipient=r['recipient'],
        cases=[dict(role=x['role'],surface=x['surface'],lemma=x['lemma'],case=x['case'],source=x['source']) for x in r['case_assignments']]) for r in row['possible']]),ensure_ascii=False))
print(json.dumps({w:{case:m.noun_options(w,case) for case in ('nom','acc','dat')} for w in ('Piotr','Marek','Klucz','Ewa')},ensure_ascii=False))
