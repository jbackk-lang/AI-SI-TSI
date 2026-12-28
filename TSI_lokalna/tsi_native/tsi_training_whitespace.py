"""Training-only varied separators; never normalize or rewrite evaluation input."""
import re

def varied_separator_lesson(row,rng,excluded):
    gaps=list(re.finditer(r'\s+',row['text']))
    if len(gaps)<2:return row
    gap=rng.choice(gaps)
    separator=rng.choice(('\t','\n',' \n ', '\t '))
    text=row['text'][:gap.start()]+separator+row['text'][gap.end():]
    if text in excluded:return row
    # Only formatting changes; all tokens and their order are unchanged.
    assert text.split()==row['text'].split()
    return {**row,'text':text,'separator_lesson':True}
