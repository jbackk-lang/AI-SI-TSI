"""Explicit, fully consumed ratio grammar and taught aliases; no guessed synonyms."""
import re,unicodedata

def plain(text):
    text=unicodedata.normalize('NFKD',text.lower().replace('ł','l'))
    return ' '.join(''.join(c for c in text if not unicodedata.combining(c)).split())

SIDES=[
 r'(?:przyprostokatna|bok) (?:naprzeciw (?:wybranego )?kata|przeciwlegl[ay] do (?:wybranego )?kata)',
 r'(?:przyprostokatna|bok) (?:przy (?:wybranym )?kacie|przylegl[ay] do (?:wybranego )?kata)',
 r'(?:przeciwprostokatna|bok naprzeciw kata prostego)']
PREFIXES=[
 r'(?:w liczniku(?: ulamka| ilorazu)? (?:jest|stoi)|licznik(?: ulamka| ilorazu)?(?: to)?|licznikiem(?: ulamka)? jest|u gory(?: ilorazu| ulamka)? jest|na gorze(?: ilorazu| ulamka)? jest|gore ulamka zajmuje|jako licznik (?:wybieramy|wystepuje)|w gornej czesci (?:ilorazu|ulamka) jest)',
 r'(?:w mianowniku(?: ulamka| ilorazu)? (?:jest|stoi)|mianownik(?: ulamka| ilorazu)?(?: to)?|mianownikiem(?: ulamka)? jest|na dole(?: ilorazu| ulamka)? jest|u dolu(?: ilorazu| ulamka)? jest|dol ulamka zajmuje|jako mianownik (?:wybieramy|wystepuje)|w dolnej czesci (?:ilorazu|ulamka) jest)']
CANON=['przyprostokątna naprzeciw kąta','przyprostokątna przy kącie','przeciwprostokątna']

def parse_ratio(text):
    if not isinstance(text,str) or not 1<=len(text.strip())<=512:raise ValueError('Podaj opis ilorazu do 512 znaków.')
    source=text.strip().rstrip('.!?').strip();folded=plain(source)
    single=re.fullmatch(r'(?:dzielimy|podziel) (.+?) przez (.+)',folded)
    parts=[]
    if single:
        # The strict grammar consumes both operands and the entire sentence.
        for role,value in enumerate(single.groups()):
            matches=[i for i,p in enumerate(SIDES) if re.fullmatch(p,value)]
            if len(matches)!=1:raise ValueError('Nie rozpoznano jednoznacznie '+('licznika' if role==0 else 'mianownika')+': „'+value+'”.')
            parts.append({'text':source,'role':role,'side':matches[0]})
    else:
        clauses=[c.strip() for c in re.split(r'[.!?]+',source) if c.strip()]
        if len(clauses)!=2:raise ValueError('Podaj licznik i mianownik w dwóch zdaniach albo „dzielimy … przez …”.')
        for clause in clauses:
            matches=[];value=plain(clause)
            for role,prefix in enumerate(PREFIXES):
                match=re.fullmatch(prefix+r'\s*:?\s+(.+)',value)
                if match:
                    for side,pattern in enumerate(SIDES):
                        if re.fullmatch(pattern,match[1]):matches.append((role,side))
            if len(matches)!=1:raise ValueError('Nie można jednoznacznie przypisać całego fragmentu „'+clause+'”. Podaj jedną rolę i jeden rodzaj boku.')
            role,side=matches[0];parts.append({'text':clause,'role':role,'side':side})
    if {p['role'] for p in parts}!={0,1}:raise ValueError('Potrzebny jest jeden licznik i jeden mianownik; role się powtarzają.')
    for part in parts:part['canonical']=('Licznik' if part['role']==0 else 'Mianownik')+' to '+CANON[part['side']]+'.'
    return parts
