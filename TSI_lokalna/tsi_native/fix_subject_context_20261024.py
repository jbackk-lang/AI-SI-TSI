from pathlib import Path
R=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app')))
p=R/'dashboard/course-workbench.js';s=p.read_text(encoding='utf-8')
s=s.replace("['/matryca','Jednostki','Units']", "['/akademickie#task=relations','Jednostki','Units'],['/matryca','Matryca','Operation matrix']")
s=s.replace("return ['matrix','logic','audit'].includes(task)?task:'integral';", "return task==='relations'?'units':['classical','kleene','logic'].includes(task)?'logic':['matrix','audit'].includes(task)?task:'integral';")
p.write_text(s,encoding='utf-8')
print('Bank ćwiczeń: jednostki i oba rodzaje logiki trafiają do właściwych tematów.')
