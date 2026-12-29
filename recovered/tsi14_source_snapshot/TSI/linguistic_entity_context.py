"""Source-scoped lexical identity features, never role/value guesses.

Grammatical gender distinguishes dictionary senses such as a masculine given
name and an indeclinable feminine surname. Number/case are not frozen: they
vary with a sentence's role or quantity. Conflicting source features widen the
set of possible senses instead of selecting one arbitrarily.
"""
from copy import deepcopy
import unicodedata

def entity_key(text):
    return unicodedata.normalize('NFC',text).casefold()

def merge_entity_context(context,frames):
    result=deepcopy(context or {})
    for frame in frames:
        for assignment in frame.get('case_assignments',[]):
            lemma=assignment.get('lemma');gender=assignment.get('gender')
            if not lemma or not gender:continue
            key=entity_key(lemma)
            values=set(result.get(key,{}).get('gender',[]));values.add(gender)
            result[key]={'gender':sorted(values)}
    return result

class ContextualMorphology:
    def __init__(self,base,context):
        self.base=base;self.context=deepcopy(context or {})
    def __getattr__(self,name):return getattr(self.base,name)
    def noun_options(self,phrase,case):
        rows=self.base.noun_options(phrase,case)
        selected=[]
        for row in rows:
            allowed=self.context.get(entity_key(row['lemma']),{}).get('gender',[])
            if not allowed or not row.get('gender') or row['gender'] in allowed:selected.append(row)
        return selected
