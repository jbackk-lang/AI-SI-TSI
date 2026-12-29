"""Bounded English possession grammar, mapped to shared Polish concept lemmas.

Explicit lexicon and rules; not a general translator or a learned language model.
"""
import re

NON_NAMES={'i','you','he','she','it','we','they','who','what','this','that','these','those','someone','somebody','something','everyone','everybody','nobody','nothing','there','a','an','the','if','then','and','or','but','yes','no'}
def is_name(token):return bool(token and token[0].isupper() and token.casefold() not in NON_NAMES)

# English singular concept, shared lemma, indefinite article (None = mass noun).
LEXICON={
    'map':('mapa','a'),'book':('książka','a'),'bag':('torba','a'),
    'parcel':('paczka','a'),'package':('paczka','a'),'newspaper':('gazeta','a'),
    'key':('klucz','a'),'ticket':('bilet','a'),'notebook':('zeszyt','a'),
    'car':('samochód','a'),'bicycle':('rower','a'),'bike':('rower','a'),
    'phone':('telefon','a'),'computer':('komputer','a'),
    'umbrella':('parasol','an'),'backpack':('plecak','a'),
    'letter':('list','a'),'document':('dokument','a'),
    'table':('stół','a'),'chair':('krzesło','a'),'cup':('kubek','a'),
    'pen':('długopis','a'),'pencil':('ołówek','a'),
    'apple':('jabłko','an'),'orange':('pomarańcza','an'),
    'watch':('zegarek','a'),'ball':('piłka','a'),
    'water':('woda',None),'coffee':('kawa',None),
}

def object_concept(article,noun):
    entry=LEXICON.get(noun.casefold())
    if entry is None:
        if (article or '').casefold() not in ('a','an'):return None
        from english_lexicon import resolve
        return resolve(noun,(article or '').casefold())
    lemma,indefinite=entry;article=(article or '').casefold()
    # Definite references require identity/anaphora resolution, which this
    # categorical possession matrix does not yet provide. Never drop 'the'.
    if indefinite is None:
        if article!='':return None
    elif article!=indefinite:return None
    return lemma

def frame(text):
    text=text.replace('’',"'")
    m=re.fullmatch(r"\s*([^\W\d_]+)\s+(has|does not have|doesn't have)\s+(?:(a|an|the)\s+)?([^\W\d_]+)\.\s*",text,re.I)
    if not m or not is_name(m[1]):return None
    concept=object_concept(m[3],m[4])
    if concept is None:return None
    return m[1].casefold(),concept,m[2].casefold()=='has'

def question(text):
    m=re.fullmatch(r'\s*Does\s+([^\W\d_]+)\s+have\s+(?:(a|an|the)\s+)?([^\W\d_]+)\s*\?\s*',text,re.I)
    if not m or not is_name(m[1]):return None
    concept=object_concept(m[2],m[3])
    if concept is None:return None
    phrase=((m[2].casefold()+' ') if m[2] else '')+m[3].casefold()
    return dict(actor=m[1].casefold(),object=concept,language='en',name=m[1],phrase=phrase)

def render(query,state,conflict=False):
    subject=query['name'];phrase=query['phrase'];proposition=subject+' has '+phrase
    if state=='T':return 'Yes. '+proposition+'.'
    if state=='F':return 'No. '+subject+' does not have '+phrase+'.'
    if conflict:return 'The text contains conflicting information about whether '+proposition+'.'
    return 'The text does not establish whether '+proposition+'.'

def lexical_details(source,question):
    from english_lexicon import noun as lookup
    text=(question+' '+source).replace('’',"'")
    pattern=r"(?:have|has)\s+(?:(a|an|the)\s+)?([^\W\d_]+)"
    result=[];seen=set()
    for m in re.finditer(pattern,text,re.I):
        word=m[2].casefold();article=(m[1] or '').casefold()
        if word in LEXICON or (word,article) in seen:continue
        seen.add((word,article));result.append(lookup(word,article))
    return result

def clarification(source,question):
    base='I could not fully match the question or every clause of the source.'
    for detail in lexical_details(source,question):
        word=detail['word'];status=detail['status']
        if status=='unknown':return base+' The noun “'+word+'” is not in the installed dictionary.'
        if status=='article_mismatch':return base+' Check the article before “'+word+'”; pronunciation permits '+', '.join(detail['permitted'])+'.'
        if status=='inflected':return base+' Use a singular noun for “'+word+'”; possible lemmas: '+', '.join(detail['lemmas'])+'.'
        if status=='pronunciation_unavailable':return base+' I found “'+word+'”, but cannot verify its a/an pronunciation.'
        if status=='unavailable':return base+' The extended dictionary could not be loaded or verified.'
    return base+' Use a full name and a supported singular noun, for example: Does Anna have a map?'
