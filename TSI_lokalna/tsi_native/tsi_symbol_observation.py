"""Object perception for an explicit collection of visible symbol markers.

The reader emits one unit token per observed object, never a numeric answer.
Only cardinality observations erase appearance; geometry and ordinary prose
must retain the original symbols. Graphemes, not UTF-8 bytes, define markers.
"""
from dataclasses import dataclass
import re
import unicodedata
import regex


@dataclass(frozen=True)
class CollectionObservation:
    objects: tuple[str, ...]

    def unit_source(self):
        return 'Policz elementy: [' + ''.join('●' for _ in self.objects) + ']'


def read_collection(text):
    match = re.fullmatch(r'Policz elementy:\s*\[([^\[\]]*)\]\s*', text, re.DOTALL)
    if match is None:
        return None
    if len(match[1].encode('utf-8')) > 4096:
        raise ValueError('Symbol observation exceeds the input bound')
    objects = []
    for glyph in regex.findall(r'\X', match[1]):
        if glyph.isspace():
            continue
        # An explicit marker collection is not an implicit word/number parser.
        if unicodedata.category(glyph[0])[0] not in ('P', 'S'):
            raise ValueError('Use visible symbol markers as collection elements')
        objects.append(glyph)
    if len(objects) > 128:
        raise ValueError('Too many observed objects')
    return CollectionObservation(tuple(objects))
