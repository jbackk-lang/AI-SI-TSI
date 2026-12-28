"""Training-only byte alignment of matching Unicode source/answer fragments.

A changed punctuation mark does not disable copying an entire correct clause.
Returns source positions (including BOS offset), never a generated answer.
"""
from difflib import SequenceMatcher

def aligned_positions(source,answer):
    source_offsets=[0];target_offsets=[0]
    for char in source:source_offsets.append(source_offsets[-1]+len(char.encode('utf-8')))
    for char in answer:target_offsets.append(target_offsets[-1]+len(char.encode('utf-8')))
    pairs=[]
    for block in SequenceMatcher(None,source,answer,autojunk=False).get_matching_blocks():
        fragment=answer[block.b:block.b+block.size]
        if block.size<3 or not any(c.isalnum() for c in fragment):continue
        size=target_offsets[block.b+block.size]-target_offsets[block.b]
        pairs.extend((target_offsets[block.b]+j,1+source_offsets[block.a]+j) for j in range(size))
    return pairs
