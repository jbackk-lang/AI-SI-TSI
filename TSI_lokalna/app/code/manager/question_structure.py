"""Recognized worksheet scaffolding; never silently discard task conditions."""
import re
from physical_units import plain

def questions(text):
    t=text.strip()
    header=re.match(r'(?is)^do każdego z pytań wybierz prawidłową odpowiedź\.\s*',t)
    if header:
        t=t[header.end():]
        bank=re.match(r'(?is)^(?:(?:tak|nie)[,\s]+)+(?:tak|nie)\s*\n',t)
        if bank:t=t[bank.end():]
    # Labels and blanks have no mathematical meaning; other text stays visible.
    t=re.sub(r'(?m)^\s*[a-z]\)\s*','',t)
    t=re.sub(r'\.{3,}','',t)
    return [q.strip().rstrip('.! ') for q in t.split('?') if q.strip().strip('.! ')]

def circle_definition(t):
    # Parse the subject and defining property independently of the truth value.
    m=re.fullmatch(r'czy (cieciwa|srednica) nazywamy (?:kazdy|kazda) (odcinek|cieciwe),? (?:ktorego|ktora) (.+)',t)
    if not m:return None
    subject,base,property=m.groups()
    prop=property.strip()
    if prop=='konce leza na okregu': defining='chord'
    elif prop=='przechodzi przez srodek okregu': defining='diameter'
    else:return None
    intended='chord' if subject=='cieciwa' else 'diameter'
    if defining=='chord' and base!='odcinek':return None
    if defining=='diameter' and base!='cieciwe':return None
    truth=intended==defining or (intended=='chord' and defining=='diameter')
    return {'kind':'definition_check','truth':truth,
      'reply':('Tak. ' if truth else 'Nie. ')+('Cięciwa to odcinek łączący dwa punkty okręgu.' if defining=='chord' else 'Cięciwa przechodząca przez środek okręgu jest średnicą.'),
      'proof':'Definicja cięciwy i średnicy; nie utożsamiam dowolnej cięciwy ze średnicą.'}

def strict_chord_relation(t):
    m=re.fullmatch(r'czy (srednica|promien) okregu jest (wieksz[ay]|mniejsz[ay]|dluzsz[ay]|krotsz[ay]) od kazdej cieciwy niebedacej srednica',t)
    if not m:return None
    subject,comparison=m.groups()
    greater=comparison.startswith(('wieksz','dluzsz'))
    # In units of r: diameter=2, radius=1, every non-diameter chord c satisfies 0<c<2.
    value=2 if subject=='srednica' else 1
    truth=greater and value==2
    reply=('Tak. Każda cięciwa niebędąca średnicą jest ściśle krótsza od średnicy.' if truth
           else 'Nie. Z podanego przedziału długości cięciw wynika kontrprzykład.')
    witness=None if truth else {'radius':'1','diameter':'2','chord':'3/2' if greater else '1/2','subject':str(value),'verified':True}
    return {'kind':'strict_chord_relation','truth':truth,'reply':reply,
            'proof':'Dla r>0: d=2r oraz 0<c<2r, gdy cięciwa nie jest średnicą.', 'witness':witness}
