"""Conservative implicit multiplication, with diagnostic offset preservation."""
import re

def implicit(text,positions=None):
    positions=list(range(len(text))) if positions is None else positions
    insert=set(m.end() for m in re.finditer(r'(?<=[0-9)])(?=\s*(?:x\b|\())|\bx(?=\s*\()',text))
    output='';mapped=[]
    for i,c in enumerate(text):
        if i in insert:
            output+='*';mapped.append(positions[i])
        output+=c;mapped.append(positions[i])
    return output,mapped
