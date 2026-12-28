"""Offline WordNet noun senses plus CMU pronunciation, with integrity checks."""
from pathlib import Path
from functools import lru_cache
import json,hashlib

@lru_cache(maxsize=2)
def load(root):
    root=Path(root);manifest=json.loads((root/'english_wordnet.manifest.json').read_text(encoding='utf-8'))
    raw=(root/'english_wordnet.json').read_bytes()
    if len(raw)!=manifest['bytes'] or hashlib.sha256(raw).hexdigest()!=manifest['sha256']:
        raise ValueError('English dictionary integrity check failed')
    data=json.loads(raw)
    if data['schema']!='tsi.english.wordnet-cmu/1':raise ValueError('Unsupported English dictionary schema')
    return data

def noun(word,article=None,root=None):
    root=Path(root) if root else Path(__file__).parent/'data';word=word.casefold()
    try:data=load(str(root))
    except (OSError,ValueError,KeyError):return dict(status='unavailable',word=word)
    offsets=data['parts']['n'].get(word,[])
    inflected=[base for base in data['exceptions']['n'].get(word,[]) if base!=word]
    if inflected:return dict(status='inflected',word=word,lemmas=inflected)
    if not offsets and word.isalpha():
        rules=[('s',''),('ses','s'),('ves','f'),('xes','x'),('zes','z'),('ches','ch'),('shes','sh'),('men','man'),('ies','y')]
        bases=sorted({word[:-len(suffix)]+ending for suffix,ending in rules if word.endswith(suffix) and word[:-len(suffix)]+ending in data['parts']['n']})
        if bases:return dict(status='inflected',word=word,lemmas=bases)
    if not word.isalpha() or not offsets:return dict(status='unknown',word=word)
    alternatives=[dict(id='wn30:n:'+o,definition=data['senses']['n:'+o]['gloss']) for o in offsets[:3]]
    if any(base!=word for base in data['exceptions']['n'].get(word,[])):
        return dict(status='inflected',word=word,lemmas=data['exceptions']['n'][word])
    permitted=data['articles'].get(word,[])
    if not permitted:return dict(status='pronunciation_unavailable',word=word)
    if article not in permitted:return dict(status='article_mismatch',word=word,permitted=permitted)
    if len(offsets)==1:
        concept='wn30:n:'+offsets[0];concept=data['legacy_bridges'].get(concept,concept);mode='one_dictionary_sense'
    else:
        # Keep an ambiguous word as its lexical assertion; do not pick its first
        # sense or equate it to an arbitrary synonym/translation.
        concept='en:lexeme:'+word;mode='lexical_identity_only'
    return dict(status='ready',word=word,concept=concept,mode=mode,sense_count=len(offsets),alternatives=alternatives,
                source='WordNet 3.0 + CMUdict',countability='not supplied by WordNet')

def resolve(word,article):
    result=noun(word,article)
    return result.get('concept') if result['status']=='ready' else None
