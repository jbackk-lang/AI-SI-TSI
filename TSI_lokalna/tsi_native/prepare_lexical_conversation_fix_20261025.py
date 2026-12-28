from pathlib import Path
import ast,shutil
W=Path(__file__).resolve().parent;APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));R=W/'lexicon-conversation-fix-20261025';R.mkdir(exist_ok=True)
source=(APP/'assistant.py').read_text(encoding='utf-8')
old="  mode=data.get('mode','auto');result=self.route(mode,text.strip(),data,session)\n  result=self.incubator().apply(text.strip(),data,session,memory_profile or session,result)"
new="  mode=data.get('mode','auto');lexical=self.lexicon().before_route(text.strip(),data,session,memory_profile or session)\n  result=lexical if lexical is not None else self.route(mode,text.strip(),data,session)\n  if lexical is not None:data['_understanding']['goal']='lexical_definition'\n  if not result.get('lexical_understanding'):result=self.incubator().apply(text.strip(),data,session,memory_profile or session,result)"
assert source.count(old)==1;source=source.replace(old,new);ast.parse(source);(R/'assistant.py').write_text(source,encoding='utf-8');shutil.copy2(W/'lexicon_service.py',R/'lexicon_service.py')
print('Prepared pending-question and user-definition binding; no UI changes')
