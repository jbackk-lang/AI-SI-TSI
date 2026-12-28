from pathlib import Path
import json,re
w=Path('work/tsi-native-source/joint-v1');r=json.loads((w/'fresh-report.json').read_text(encoding='utf-8'));rows=[x for x in r['outputs'] if x['kind']=='dialogue_grounded'];valid=[]
norm=lambda s:re.sub(r'\s+',' ',s.strip()).casefold()
for x in rows:
 obj=x['answer'].split(' ma ',1)[1].rsplit(' [S',1)[0];sid=x['expected_source'];allowed={norm(x['answer']),norm(obj+' ['+sid+']')};ok=norm(x['generated']) in allowed;valid.append({'prompt':x['prompt'],'generated':x['generated'],'acceptable_full_or_object_answer':ok,'exact_full_sentence':x['exact']})
report={'scope':'Supplementary manual-criteria audit: the question asks which object; an exact object-only answer with the correct citation is acceptable. Does not replace the frozen full-sentence metric.','correct':sum(x['acceptable_full_or_object_answer'] for x in valid),'n':len(valid),'rows':valid};(w/'fresh-short-answer-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print({k:v for k,v in report.items() if k!='rows'})
