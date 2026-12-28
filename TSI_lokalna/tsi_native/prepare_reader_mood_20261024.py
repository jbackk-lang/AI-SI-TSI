from pathlib import Path
import hashlib,json
W=Path(__file__).resolve().parent;R=W/'reader-mood-disambiguation-20261024-v1';R.mkdir(exist_ok=True)
path=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/case_frame_parser.py')))
old=path.read_text(encoding='utf-8')
needle="row.get('kind') in ('fin','praet','bedzie','impt')"
assert old.count(needle)==1
new=old.replace(needle,"row.get('kind') in ('fin','praet','bedzie') and row.get('mood')!='imperative'")
(R/'before.py').write_text(old,encoding='utf-8')
(R/'candidate.py').write_text(new,encoding='utf-8')
meaning_path=path.with_name('meaning_solver.py')
meaning_old=meaning_path.read_text(encoding='utf-8')
old_analyze=''' def analyze(self,text):
  frames=[];unparsed=[]
  for sentence in split_text(text)[:40]:
   frame,reason=parse(sentence,morphology=self.morphology)
   if frame:frames.append(frame)
   else:unparsed.append(dict(text=sentence,reason=reason))'''
new_analyze=''' def analyze(self,text,entity_context=None):
  from linguistic_entity_context import ContextualMorphology,merge_entity_context
  frames=[];unparsed=[];entities=merge_entity_context(entity_context,[])
  for sentence in split_text(text)[:40]:
   frame,reason=parse(sentence,morphology=ContextualMorphology(self.morphology,entities))
   if frame:
    frames.append(frame);entities=merge_entity_context(entities,[asdict(frame)])
   else:unparsed.append(dict(text=sentence,reason=reason))'''
assert meaning_old.count(old_analyze)==1
meaning_new=meaning_old.replace(old_analyze,new_analyze)
old_return="scope='bounded_relational_frames_v1',provenance='user_text')"
assert meaning_new.count(old_return)==1
meaning_new=meaning_new.replace(old_return,"scope='bounded_relational_frames_v1',provenance='user_text',entity_context=entities)")
old_question="analysis=self.analyze(text);query,reason=parse(question,question=True,morphology=self.morphology)"
assert meaning_new.count(old_question)==1
meaning_new=meaning_new.replace(old_question,"from linguistic_entity_context import ContextualMorphology\n  analysis=self.analyze(text);query,reason=parse(question,question=True,morphology=ContextualMorphology(self.morphology,analysis['entity_context']))")
old_audit="original=self.analyze(source);proposed=self.analyze(candidate);issues=[]"
assert meaning_new.count(old_audit)==1
meaning_new=meaning_new.replace(old_audit,"original=self.analyze(source);proposed=self.analyze(candidate,entity_context=original['entity_context']);issues=[]")
compile(meaning_new,'meaning_solver.py','exec')
(R/'before_meaning.py').write_text(meaning_old,encoding='utf-8')
(R/'candidate_meaning.py').write_text(meaning_new,encoding='utf-8')
(R/'protocol.json').write_text(json.dumps(dict(date='2026-10-24',
    change='Exclude unsupported imperative interpretations before counting predicates in declarative/question grammar',
    before_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),candidate_sha256=hashlib.sha256(new.encode()).hexdigest(),
    weights_changed=False,case_assignment_unchanged=True,lexical_forms_retained=True,
    source_scoped_entity_features=['gender'],case_and_number_not_frozen=True,
    meaning_before_sha256=hashlib.sha256(meaning_path.read_bytes()).hexdigest(),
    meaning_candidate_sha256=hashlib.sha256(meaning_new.encode()).hexdigest()),indent=2),encoding='utf-8')
