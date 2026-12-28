"""Deploy diagnostic annotation, preserving current answers and all model weights."""
from pathlib import Path
import shutil,json,hashlib
W=Path(__file__).resolve().parent;APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
B=APP/'archive/before-timdr-language-20261024-v1';B.mkdir(parents=True,exist_ok=True)
source=(APP/'assistant.py').read_text(encoding='utf-8')
anchor='  from quantized_dialogue import QuantizedDialogue\n'
hook="  from timdr_language_service import annotate as annotate_timdr\n  result=annotate_timdr(self,text,result,session)\n"
if hook not in source:
    if source.count(anchor)!=1:raise ValueError('Unrecognized assistant insertion point')
    source=source.replace(anchor,hook+anchor)
compile(source,'assistant.py','exec')
phrase_source=(APP/'sentence_composer.py').read_text(encoding='utf-8')
old="""  try:
   self.load();plans=self.model.plans(features(chunks).unsqueeze(0),beam=3)
  except (OSError,ValueError,RuntimeError,KeyError):return dict(status='fallback',reason='model_unavailable')
  attempts=[]
  for score,path in plans:
   candidate=surface(chunks,path)
   if candidate is None:attempts.append(dict(state='incomplete'));continue
   audit=self.meaning.audit(source,candidate);attempts.append(dict(state=audit['state'],candidate=candidate))
   if audit['state']=='supported':return dict(status='generated',sentence=candidate,model_id=self.meta['model_id'],attempts=attempts,source=source,scope='learned_order_of_validated_source_phrases')
  return dict(status='fallback',reason='no_validated_plan',attempts=attempts)
"""
replacement="""  try:self.load()
  except (OSError,ValueError,RuntimeError,KeyError):return dict(status='fallback',reason='model_unavailable')
  from timdr_phrase_controller import compose
  return compose(self,source,analysis,chunks,features,surface)
"""
if 'from timdr_phrase_controller import compose' not in phrase_source:
    if old not in phrase_source:raise ValueError('Unrecognized phrase-generator insertion point')
    phrase_source=phrase_source.replace(old,replacement)
compile(phrase_source,'sentence_composer.py','exec')
records=[]
for name in ('timdr_language.py','timdr_language_observers.py','timdr_language_service.py','timdr_constrained_decoding.py','timdr_dynamic_context.py','timdr_phrase_controller.py','assistant.py','sentence_composer.py'):
    target=APP/name
    if target.exists() and not (B/name).exists():shutil.copy2(target,B/name)
    if name=='assistant.py':target.write_text(source,encoding='utf-8')
    elif name=='sentence_composer.py':target.write_text(phrase_source,encoding='utf-8')
    else:
        compile((W/name).read_text(encoding='utf-8'),name,'exec')
        shutil.copy2(W/name,target)
    records.append(dict(file=name,sha256=hashlib.sha256(target.read_bytes()).hexdigest()))
(W/'timdr-language-20261024-v1/deployment.json').write_text(json.dumps(dict(files=records,weights_changed=False,
    application_behavior='Matrix-controlled neural phrase search (beam 3, then 6 only on failure) and response annotation. Unknown input stays unresolved.',
    neural_revision_runtime='Research runtime with explicit semantic context only'),indent=2),encoding='utf-8')
print(json.dumps(dict(files=len(records),weights_changed=False)))
