"""Conservative equivalence of public knowledge questions, before answer checks."""
import re
from .web_search import query_text

def equivalent(gate,left,right):
    a=gate.frame(left,query_text(left));b=gate.frame(right,query_text(right))
    # A definition is not a request for cause, date, amount or instructions.
    family=lambda intent:'definition' if intent in ('lookup','definition') else intent
    if family(a['intent'])!=family(b['intent']):return False
    if sorted(re.findall(r'-?\d+(?:[.,]\d+)?',left))!=sorted(re.findall(r'-?\d+(?:[.,]\d+)?',right)):return False
    if a.get('negated')!=b.get('negated') or a.get('identifiers')!=b.get('identifiers'):return False
    x=a.get('concepts',[]);y=b.get('concepts',[])
    if not x or len(x)!=len(y):return False
    # Full one-to-one concept coverage; partial overlap cannot select a lesson.
    remaining=list(y)
    for concept in x:
        matches=[i for i,other in enumerate(remaining) if set(concept['forms'])&set(other['forms'])]
        if len(matches)!=1:return False
        remaining.pop(matches[0])
    return not remaining

def find(db,gate,question,language):
    exact=db.execute("SELECT id,question,answer,sources,review FROM lessons WHERE lower(question)=lower(?) AND state='approved_by_user' AND language=? ORDER BY id DESC LIMIT 1",(question,language)).fetchone()
    if exact:return exact,'exact_question'
    rows=db.execute("SELECT id,question,answer,sources,review FROM lessons WHERE state='approved_by_user' AND language=? ORDER BY id DESC LIMIT 200",(language,)).fetchall()
    matches=[r for r in rows if equivalent(gate,question,r[1])]
    # Conflicting approved lessons must be resolved, not selected by recency.
    if not matches or len({(r[2],r[3]) for r in matches})!=1:return None,None
    return matches[0],'complete_lexical_concept_match'
