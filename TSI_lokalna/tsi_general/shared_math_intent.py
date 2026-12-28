"""Lightweight intent hints for consumers; execution stays in the shared TSI."""
import re,unicodedata

def identify(text):
    t=''.join(c for c in unicodedata.normalize('NFKD',text.casefold().replace('ł','l')) if not unicodedata.combining(c)).strip()
    if re.match(r'^(?:(?:prosze|please)\s+)?(?:przelicz|zamien|convert)\s+-?\d',t):topic='unit_conversion'
    elif re.match(r'^(?:audyt|audit|sprawdz|check)\b[^:\n]*(?:rownan|equation|krok|steps?|tozsamosc|identity)[^:\n]*(?::|\n)',t):topic='equation_audit'
    elif re.search(r'\b(?:trojkat\w*|triangle)\b',t) and re.search(r'\b(?:kat\w*|angles?)\b',t) and re.search(r'\b(?:oblicz|policz|wyznacz|find|calculate|remaining)\b',t) and not re.search(r'\b(?:bok\w*|sides?|wysokosc\w*|height|zewnetrzn\w*|exterior|radian\w*)\b',t):topic='interior_triangle_angles'
    elif re.search(r'\d',t) and re.search(r'\b(?:rowerzyst\w*|jedzie|pokona\w*|przebyl\w*|ruch\w*|predkosc\w*|speed|cyclist|travels?|distance)\b',t):topic='motion_task'
    else:return None
    return dict(schema='tsi.request_decision/1',act='request_execution',topic=topic,method='shared_math_consumer_intent')
