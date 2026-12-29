"""Conservative PL/EN sentence spans, preserving the original characters.

This is segmentation, not a grammar or semantic correctness detector.
Ambiguous sentence-final abbreviations use the following word's case.
"""
import re

_INTERNAL={'np','tj','tzn','tzw','m.in','dr','prof','mgr','inż','hab','lek','ul','al','pl','nr','im','św',
           'mr','mrs','ms','dr','prof','e.g','i.e','vs'}
_MAY_END={'itd','itp','etc','r','godz','min','sek','str','ust','pkt','art','por','zob'}
_BOUNDARY=re.compile(r'[.!?]+[\"\'”’»\)\]]*(?=\s|$)|\n+')
_WORD=re.compile(r'[^\W\d_]+(?:\.[^\W\d_]+)*$',re.UNICODE)

def sentence_spans(text):
    if not isinstance(text,str):raise TypeError('Expected text')
    spans=[];start=0
    for match in _BOUNDARY.finditer(text):
        end=match.end();mark=match.group()
        if not mark.startswith('\n') and mark.startswith('.') and not mark.startswith('..'):
            prefix=text[start:match.start()];word=_WORD.search(prefix)
            token=word.group() if word else ''
            remainder=text[end:].lstrip();lower=token.casefold()
            if remainder and (lower in _INTERNAL or
                 (lower in _MAY_END and (remainder[0].islower() or remainder[0].isdigit())) or
                 (len(token)==1 and token.isupper() and remainder[0].isupper())):
                continue
        left=start
        while left<end and text[left].isspace():left+=1
        right=end
        while right>left and text[right-1].isspace():right-=1
        if left<right:spans.append((left,right))
        start=end
    left=start
    while left<len(text) and text[left].isspace():left+=1
    if left<len(text):spans.append((left,len(text.rstrip())))
    return spans

def split_sentences(text):return [text[a:b] for a,b in sentence_spans(text)]
