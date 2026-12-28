from pathlib import Path
import hashlib,json
W=Path(__file__).resolve().parent;APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
R=W/'compound-reader-20261024-v1';R.mkdir(exist_ok=True)
files={}
for name in ['meaning_solver.py','case_frame_parser.py','sentence_composer.py','dialogue_service.py']:
    raw=(APP/name).read_text(encoding='utf-8');candidate=raw
    if name=='meaning_solver.py':
        candidate=candidate.replace("def split_text(text):return [s.strip() for s in re.split(r'(?<=[.!?])\\s+|\\n+',text) if s.strip()]",'def split_text(text):\n from sentence_boundaries import split_sentences\n return split_sentences(text)')
        start=candidate.index(' def analyze(self,text,entity_context=None):');end=candidate.index(' def answer(self,text,question):',start)
        candidate=candidate[:start]+''' def analyze(self,text,entity_context=None):
  from compound_sentence_matrix import analyze_document
  return analyze_document(text,self.morphology,entity_context,parse,key)
'''+candidate[end:]
        where="  if original['unparsed'] or proposed['unparsed']:"
        insert="  from compound_sentence_matrix import relation_signatures\n  if any(edge not in relation_signatures(original) for edge in relation_signatures(proposed)):\n   issues.append(dict(kind='unsupported_relation',message='Zmieniono powiązanie między członami zdania.'))\n"
        assert where in candidate;candidate=candidate.replace(where,insert+where)
        candidate=candidate.replace('def audit(self,source,candidate):','def audit(self,source,candidate,entity_context=None):')
        candidate=candidate.replace('original=self.analyze(source);proposed=', 'original=self.analyze(source,entity_context=entity_context);proposed=')
    elif name=='case_frame_parser.py':
        assert "if len(tokens)>16:" in raw
        candidate=candidate.replace("if len(tokens)>16:","if len(tokens)>96:")
        # Atomic clauses still require one predicate; the document reader routes
        # coordinated predicates to separate rows instead of deleting this check.
    elif name=='sentence_composer.py':
        candidate=candidate.replace('def compose(self,source):','def compose(self,source,entity_context=None):')
        candidate=candidate.replace('analysis=self.meaning.analyze(source)','analysis=self.meaning.analyze(source,entity_context=entity_context)')
        old="  if not analysis['complete'] or analysis['conflicts'] or len(analysis['frames'])!=1:return dict(status='fallback',reason='source_not_single_complete_frame')"
        new="""  if not analysis['complete'] or analysis['conflicts'] or not analysis['frames']:return dict(status='fallback',reason='source_not_complete')
  if len(analysis['frames'])>1:
   from compound_sentence_matrix import compose_multiple
   return compose_multiple(self,source,analysis)"""
        assert old in candidate;candidate=candidate.replace(old,new)
    else:
        old="def sentences(s):return [x.strip() for x in re.split(r'(?<=[.!?])\\s+|\\n+',s) if x.strip()]"
        assert old in candidate;candidate=candidate.replace(old,'def sentences(s):\n from sentence_boundaries import split_sentences\n return split_sentences(s)')
    assert raw!=candidate,name
    compile(candidate,name,'exec');(R/name).write_text(candidate,encoding='utf-8')
    files[name]=dict(before_sha256=hashlib.sha256((APP/name).read_bytes()).hexdigest(),candidate_sha256=hashlib.sha256((R/name).read_bytes()).hexdigest())
if not (R/'protocol.json').exists():(R/'protocol.json').write_text(json.dumps(dict(files=files,weights_changed=False),indent=2),encoding='utf-8')
print(json.dumps(dict(prepared=len(files)),ensure_ascii=False))
