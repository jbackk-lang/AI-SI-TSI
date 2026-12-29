"""Read a formal expression in a request without computing its truth value.

Only standalone formal clauses are accepted in prose. Multiple expressions and
additional mathematical conditions require clarification instead of guessing.
"""
import re

OPERATORS = r'IMPLIES|EQUIV|XNOR|NAND|NOR|XOR|AND|NOT|BUF|OR'
FORMAL = re.compile(r'(?:(?:' + OPERATORS + r'|[TFU])\b|[()∧∨¬→⇒↔]|<->|->|\s)+', re.I)
OP = re.compile(r'\b(?:' + OPERATORS + r')\b|[∧∨¬→⇒↔]|<->|->', re.I)
CONDITION = re.compile(r'\b(?:jeżeli|jezeli|jeśli|jesli|chyba|zakładając|zakladajac|gdy|if|unless|assuming|provided)\b|[=<>]', re.I)

def read_logic_request(text, explicit=False):
    if not isinstance(text, str) or not text.strip():
        return {'status': 'invalid', 'error': 'Empty logical expression'} if explicit else None
    if len(text) > 12000:
        return {'status': 'invalid', 'error': 'Logical request too long'} if explicit else None
    # Preserve spelling and offsets; parser validates brackets and operator arity.
    stripped = text.strip()
    if FORMAL.fullmatch(stripped) and (explicit or OP.search(stripped)):
        return {'status': 'ready', 'expression': stripped, 'span': [text.index(stripped), text.index(stripped)+len(stripped)]}
    candidates = []
    for clause in re.finditer(r'[^:.!?;\n]+', text):
        value = clause[0].strip()
        if FORMAL.fullmatch(value) and OP.search(value):
            start = clause.start() + len(clause[0]) - len(clause[0].lstrip())
            candidates.append((value, start, start+len(value)))
    if len(candidates) > 1:
        return {'status': 'invalid', 'error': 'Multiple logical expressions; select one expression'}
    if candidates:
        value, start, end = candidates[0]
        outside = text[:start] + ' ' + text[end:]
        if CONDITION.search(outside):
            return {'status': 'invalid', 'error': 'Additional conditions require clarification'}
        # An operator outside the selected clause may be another, malformed task.
        # Ignore ordinary lowercase English conjunctions in surrounding prose.
        if re.search(r'\b(?:IMPLIES|EQUIV|XNOR|NAND|NOR|XOR|AND|NOT|BUF|OR)\b|[∧∨¬→⇒↔]', outside):
            return {'status': 'invalid', 'error': 'Additional logical expression requires clarification'}
        return {'status': 'ready', 'expression': value, 'span': [start, end]}
    if explicit or re.search(r'\b(?:logik\w*|logic\w*)\b', text, re.I) and OP.search(text):
        return {'status': 'invalid', 'error': 'Separate the formal expression from the description with a colon'}
    return None
