import json
from pathlib import Path
from figure_geometry import schema,triangle_parts,implication
from parts_reader import classify as read_part,MEANINGS
from figure_student import classify as read_figure

ROOT=Path(__file__).parent
def run(request):
    action=request.get('action')
    if action=='figure_schema':
        reports={}
        for key,folder in (('parts','parts_artifacts'),('figures','figure_artifacts')):
            report=json.loads((ROOT/folder/'report.json').read_text(encoding='utf-8'));reports[key]={'qualified':report['qualified'],'dev_correct':report['dev']['correct'],'dev_n':report['dev']['n'],'reserved_correct':report['reserved']['correct'],'reserved_n':report['reserved']['n'],'baseline_dev':report['baseline_dev']}
        return schema()|{'reports':reports,'meanings':MEANINGS}
    if action=='figure_parts':return triangle_parts(request.get('points'),request.get('base',0))
    if action=='parts_describe':return read_part(request.get('text',''))
    if action=='figure_classify':return read_figure(request.get('points'))
    if action=='figure_implication':return implication(request.get('source'),request.get('target'))
    raise ValueError('Nieznane ćwiczenie figur.')
