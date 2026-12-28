from pathlib import Path
ROOT=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));W=Path(__file__).parent;stage=W/'knowledge-deploy'
s=(ROOT/'assistant.py').read_text(encoding='utf-8')
needle='  from knowledge_service import route as knowledge_route\n'
assert s.count(needle)==1
s=s.replace(needle,"  from offline_dictionary import route as dictionary_route\n  dictionary=dictionary_route(self,mode,text,data)\n  if dictionary is not None:return dictionary\n"+needle)
s=s.replace('def status(self):return dict(',"def status(self):return dict(offline_dictionary=json.loads((self.root/'data/offline_dictionary/manifest.json').read_text(encoding='utf-8')),")
(stage/'assistant.py').write_text(s,encoding='utf-8')
s=(W/'knowledge_service.py').read_text(encoding='utf-8')
needle="    if not explicit and data.get('use_material') is True:"
assert s.count(needle)==1
s=s.replace(needle,"    if not explicit:\n        from offline_dictionary import answer as dictionary_answer\n        local=dictionary_answer(app,query,language)\n        if local is not None:\n            local['knowledge_request']=decision\n            return local\n"+needle)
(stage/'knowledge_service.py').write_text(s,encoding='utf-8')
