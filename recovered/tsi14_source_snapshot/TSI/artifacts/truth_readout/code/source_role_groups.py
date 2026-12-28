"""Explicit source roles shared by direct encoder inference and training.

groups[j] denotes the source of token j+1, matching the retained encoder contract.
Only declared source contents receive roles; instructions and headings do not.
"""
from source_spans import SOURCE_PATTERN


def source_role_groups(text, encoded):
    spans = []
    for match in SOURCE_PATTERN.finditer(text):
        sid = int(match[1])
        if sid not in (1, 2):
            raise ValueError('This encoder supports explicit source identifiers S1 and S2')
        spans.append((sid, match.start(2), match.end(2)))
    groups = [0] * (len(encoded.ids) + 3)  # BOS, USER, prompt, ASSISTANT
    for i, (start, end) in enumerate(encoded.offsets):
        for sid, a, z in spans:
            if end > a and start < z:
                groups[i + 1] = sid
    return groups
