from pathlib import Path
import ast,json,re,shutil,subprocess
W=Path(__file__).resolve().parent;R=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app')));B=R/'backups/before-concept-answers-20261024';B.mkdir(exist_ok=True)
for name in ['dashboard/glossary.html','application_tutor.py','application_tsi_gateway.py']:
 target=R/name;old=B/name;old.parent.mkdir(parents=True,exist_ok=True)
 if not old.exists():shutil.copy2(target,old)
shutil.copy2(W/'concept_reference.py',R/'concept_reference.py')
from concept_reference import DataScript,normalize
page=R/'dashboard/glossary.html';text=page.read_text(encoding='utf-8');parser=DataScript();parser.feed(text);data=''.join(parser.parts);rows=json.loads(data)
tree=ast.parse((R/'code/manager/geometry_foundations.py').read_text(encoding='utf-8'));concepts=next(ast.literal_eval(node.value) for node in tree.body if isinstance(node,ast.Assign) and any(isinstance(name,ast.Name) and name.id=='CONCEPTS' for name in node.targets))
english={'point':('Point','A point specifies a location and has no length, width or thickness.'),'line':('Line','A straight line extends without endpoints in both directions.'),'ray':('Ray','A ray starts at one endpoint and extends indefinitely in one direction.'),'segment':('Line segment','A line segment is a straight part between two endpoints and has finite length.'),'angle':('Angle','An angle has two rays with a common endpoint called its vertex. Its measure describes their relative directions, not the lengths of the drawn arms.')}
names={normalize(row.get('pl','')) for row in rows}
for key,value in concepts.items():
 if normalize(value['name']) in names:continue
 name,definition=english[key];rows.append({'id':'foundation-'+key,'pl':value['name'],'en':name,'synonyms_pl':'','synonyms_en':'','definition_pl':value['definition'],'definition_en':definition,'detail_pl':value['contrast'],'detail_en':definition,'example':'','example_en':'','topic':'foundations','demo':None,'related':[]})
replacement=json.dumps(rows,ensure_ascii=False,separators=(',',':')).replace('</','<\/');assert data in text;text=text.replace(data,replacement,1);page.write_text(text,encoding='utf-8')
p=R/'application_tutor.py';text=p.read_text(encoding='utf-8')
anchor=" if role not in ('helper','teacher','narrator'):"
insert=""" if root is not None:
  from concept_reference import lookup
  definition=lookup(root,text,language,context)
  if definition:return definition
"""
assert anchor in text;text=text.replace(anchor,insert+anchor,1)
anchor=" lines=[]"
insert=""" if isinstance(actual.get('answers'),list):
  explanations=[row.get('reply') or row.get('answer') for row in actual['answers'] if isinstance(row,dict)]
  explanations=[value for value in explanations if isinstance(value,str) and value.strip()]
  if explanations:return {'status':'contextual_help','answer':'\\n\\n'.join(explanations),'context_title':title,'answer_method':'concept_answer_content'}
"""
text=text.replace(anchor,insert+anchor,1)
text=text.replace("if len(lines)<2:lines.append(t('Narzędzie zwróciło stan: ','The tool returned status: ')+present(actual.get('status','unknown')))","if len(lines)<2:lines.append(t('Wynik nie zawiera jeszcze objaśnienia. Wskaż pojęcie albo wielkość, którą chcesz omówić.','The result has no explanation yet. Select the concept or quantity you want to discuss.'))")
ast.parse(text);p.write_text(text,encoding='utf-8')
p=R/'application_tsi_gateway.py';text=p.read_text(encoding='utf-8');anchor="     from triangle_course import read_text"
insert="""     from concept_reference import lookup
     definition=lookup(self.root,request['text'],request.get('language','pl'),request.get('task_context'))
     if definition is not None:return {'schema':'tsi.application/1','application':self.application,'operation':'text','response':definition,'connection':self.status()}
"""
assert anchor in text;text=text.replace(anchor,insert+anchor,1);ast.parse(text);p.write_text(text,encoding='utf-8')
print(json.dumps({'glossary_terms':len(rows),'concepts_use_shared_reference':True,'technical_status_not_used_as_explanation':True}))
