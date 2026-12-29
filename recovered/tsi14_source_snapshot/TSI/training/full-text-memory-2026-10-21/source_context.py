"""Immutable source context and a provenance contract for generated drafts.

Checking citation consistency is not checking that an answer is correct.
"""
from dataclasses import dataclass
import hashlib,json,re

@dataclass(frozen=True)
class SourceRecord:
    source_id: int
    text: str
    version: int = 1

    def __post_init__(self):
        if type(self.source_id) is not int or self.source_id not in (1,2):
            raise ValueError('Expected S1 or S2')
        if not isinstance(self.text,str) or not self.text.strip():
            raise ValueError('A source must contain text')
        if type(self.version) is not int or self.version<1:
            raise ValueError('Expected a positive version')

@dataclass(frozen=True)
class ContextSnapshot:
    question: str
    sources: tuple[SourceRecord, ...]

    def __post_init__(self):
        if not isinstance(self.question,str) or any(not isinstance(source,SourceRecord) for source in self.sources):
            raise TypeError('Expected text and SourceRecord objects')
        if not isinstance(self.sources, tuple):
            raise TypeError('Sources must be an immutable tuple')
        ids=[source.source_id for source in self.sources]
        if len(ids)!=len(set(ids)) or any(i not in (1,2) for i in ids):
            raise ValueError('Expected distinct S1/S2 identifiers')

    @property
    def context_id(self):
        data={'question':self.question,'sources':[(s.source_id,s.version,s.text) for s in self.sources]}
        return hashlib.sha256(json.dumps(data,ensure_ascii=False).encode()).hexdigest()

@dataclass(frozen=True)
class CheckedDraft:
    context_id: str
    selected_source: int
    text: str
    status: str
    conflicts: tuple

def check_draft(context, selected_source, text):
    available={source.source_id for source in context.sources}
    conflicts=[]
    if selected_source and selected_source not in available:
        conflicts.append(('unavailable_selected_source',selected_source))
    # Include malformed remnants such as S1] in the diagnostic, without repairing them.
    for match in re.finditer(r'\[?S(\d+)\]',text):
        source_id=int(match[1])
        if source_id!=selected_source or source_id not in available:
            conflicts.append(('citation_disagrees_with_reader',match.start(),match.end(),source_id))
        if not match[0].startswith('['):
            conflicts.append(('malformed_citation',match.start(),match.end()))
    status='source_conflict' if conflicts else 'source_consistent_draft' if selected_source else 'unverified_draft'
    return CheckedDraft(context.context_id,selected_source,text,status,tuple(conflicts))
