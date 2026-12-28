"""Bounded present-tense English source roles using the installed WordNet.

No answer bank, no translation and no unsupported modal/conditional claims.
Only an explicit named subject and one finite predicate are accepted here.
"""
import hashlib, json, re
from functools import lru_cache
from pathlib import Path

@lru_cache(maxsize=1)
def dictionary():
    config=json.loads((Path(__file__).parent/'data/native_lexical_sources.json').read_text(encoding='utf-8'))
    path=(Path(__file__).resolve().parent.parent/config['dictionary']).parent.parent/'english_wordnet.json'
    raw=path.read_bytes()
    manifest=json.loads(path.with_name('english_wordnet.manifest.json').read_text(encoding='utf-8'))
    if hashlib.sha256(raw).hexdigest()!=manifest['sha256']:raise ValueError('English dictionary checksum mismatch')
    return json.loads(raw)

def verb_lemmas(word,base=False):
    lex=dictionary();word=word.casefold();verbs=lex['parts']['v']
    if base:return {word} if word in verbs else set()
    options=set(lex['exceptions'].get('v',{}).get(word,[]))
    for suffix,replacement in (('ies','y'),('es',''),('s','')):
        if word.endswith(suffix):options.add(word[:-len(suffix)]+replacement)
    return {v for v in options if v in verbs and (word==v+'s' or word==v+'es' or v.endswith('y') and word==v[:-1]+'ies')}

def reading(clause,actor=None):
    text=clause.strip().rstrip('.')
    tokens=re.findall(r'\w+|[^\w\s]',text)
    if not 3<=len(tokens)<=20 or any(not (t.isalpha() or t.isdecimal()) for t in tokens):return None
    name=tokens[0]
    if not name[0].isupper() or not name.isascii() or actor and name.casefold()!=actor.casefold():return None
    if name.casefold() in ('the','a','an','he','she','it','they','we','i','if'):return None
    negated=len(tokens)>4 and [t.casefold() for t in tokens[1:3]]==['does','not']
    predicate=3 if negated else 1
    lemmas=verb_lemmas(tokens[predicate],base=negated)
    if not lemmas:return None
    objects=tokens[predicate+1:]
    if not objects:return None
    # A noun phrase or explicit numerical quantity; never swallow another act.
    parts=dictionary()['parts']
    allowed={'the','a','an','this','that','my','your','his','her','our','their'}
    if any(not (t.isdecimal() or t.casefold() in allowed or t.casefold() in parts['n'] or t.casefold() in parts['a']) for t in objects):return None
    if not any(t.isdecimal() or t.casefold() in parts['n'] for t in objects):return None
    return dict(text=text+'.',actor=name,actor_position=0,negated=negated,
        actor_features=[dict(pos='subst',case='nom',number='sg')],
        predicate_positions=[1,3] if negated else [1],predicate_lemmas=sorted(lemmas),
        reading='English named-subject present clause; WordNet lexical evidence',
        language='en',all_source_tokens_preserved=True)
