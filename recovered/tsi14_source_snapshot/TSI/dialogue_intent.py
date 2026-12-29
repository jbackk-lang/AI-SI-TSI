"""Compact classifier for distinguishing conversational requests."""
from functools import lru_cache
import json
from pathlib import Path
import re
import unicodedata


def features(text):
    folded = ''.join(c for c in unicodedata.normalize('NFKD',text.casefold().replace('ł','l')) if not unicodedata.combining(c))
    words = re.findall(r'[^\W_]+',folded)[:60]
    grams = {'w:'+word for word in words}
    grams.update('b:'+a+' '+b for a,b in zip(words,words[1:]))
    chars = ' '.join(words)
    grams.update('c:'+chars[i:i+3] for i in range(len(chars)-2))
    return dict.fromkeys(grams,1)


@lru_cache(maxsize=1)
def weights():
    return json.loads(Path(__file__).with_name('dialogue_intent_weights.json').read_text(encoding='utf8'))


def predict(text):
    model = weights()
    indexes = [model['vocabulary'][feature] for feature in sorted(features(text)) if feature in model['vocabulary']]
    scores = sorted(((bias+sum(row[index] for index in indexes),label)
                     for label,bias,row in zip(model['labels'],model['bias'],model['weights'])),reverse=True)
    return scores[0][1], scores[0][0]-scores[1][0]

