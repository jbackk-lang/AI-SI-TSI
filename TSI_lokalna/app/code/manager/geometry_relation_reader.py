"""Learned reading of circle length relations, checked against a typed frame.

The network chooses roles/relation; the teacher evaluates d=2r and 0<c<=d.
No complete question-to-answer table is used.
"""
import hashlib
import os
import json
import math
import re
from fractions import Fraction
from pathlib import Path
from physical_units import plain
from continuous_reader import features

ARTIFACT = Path(__file__).parent/'geometry_relation_artifacts'
CONTROL = Path(os.environ.get('TSI_GEOMETRY_CONTROL',str(Path(__file__).resolve().parents[2]/'runtime/geometry_reader_control.json')))
FORMS = {'promien':'radius','promienia':'radius','promienie':'radius','promieni':'radius',
         'srednica':'diameter','srednicy':'diameter','srednice':'diameter','srednic':'diameter',
         'cieciwa':'chord','cieciwy':'chord','cieciwe':'chord','cieciw':'chord'}
SYMBOL = {'radius':'r','diameter':'d','chord':'c'}
FACTORS = {'dwa':2,'dwie':2,'trzy':3,'cztery':4,'piec':5}


def frame(text):
    if not isinstance(text,str) or not 1<=len(text.strip())<=512:
        raise ValueError('Pytanie musi mieć od 1 do 512 znaków.')
    t=plain(text).strip(' .?!')
    if not t.startswith('czy ') or re.search(r'\b(nie|bez|zamiast|albo|lub|jesli|jezeli|innego|drugiego|niektore|niektora)\b|[=<>+*/^;]',t):
        raise ValueError('Ten czytnik wymaga jednego pytania o długości w tym samym okręgu, bez dodatkowych warunków.')
    words=re.findall(r'[a-z]+|\d+',t)
    mentions=[(i,FORMS[word]) for i,word in enumerate(words) if word in FORMS]
    comparators=[(i,'longer' if word.startswith(('dluzsz','wieksz')) else 'shorter') for i,word in enumerate(words) if word.startswith(('dluzsz','wieksz','krotsz','mniejsz'))]
    uniform=any(word.startswith(('jednakow','rown')) for word in words) or 'sama' in words
    if uniform and not comparators and len(mentions)==1 and any(word in ('wszystkie','kazde','dowolne') for word in words):
        subject=mentions[0][1]
        return {'subject':subject,'relation':'uniform','object':subject,'factor':None,'label':subject+'|uniform|'+subject,'text':t}
    if len(mentions)!=2 or len(comparators)!=1 or uniform:
        raise ValueError('Potrzebne są dwie nazwane długości i jedno porównanie albo pytanie o równość długości jednego rodzaju odcinków.')
    connectors=[i for i,w in enumerate(words) if w in ('od','niz')]
    if len(connectors)!=1 or not mentions[0][0]<comparators[0][0]<connectors[0]<mentions[1][0]:
        raise ValueError('Wskaż odcinek porównywany przed „od” lub „niż” i drugi odcinek po tym słowie.')
    numbers=[FACTORS[w] if w in FACTORS else int(w) for w in words if w in FACTORS or w.isdigit()]
    factor=None
    if 'razy' in words:
        if len(numbers)!=1 or not 2<=numbers[0]<=9:
            raise ValueError('Podaj jeden mnożnik długości od 2 do 9.')
        factor=numbers[0]
    elif numbers:
        raise ValueError('Nieprzypisana liczba w pytaniu.')
    subject,object_=mentions[0][1],mentions[1][1];relation=comparators[0][1]
    return {'subject':subject,'object':object_,'relation':relation,'factor':factor,
            'label':subject+'|'+relation+'|'+object_,'text':t}


def masked(text):
    t=plain(text).strip(' .?!')
    return re.sub(r'\b(?:dwa|dwie|trzy|cztery|piec|[2-9])\b','mnoznik',t)


def teach(f):
    subject,object_,relation,factor=(f[k] for k in ('subject','object','relation','factor'))
    # Bounds: min, max, min included, max included; arbitrary independent chords.
    ranges={'radius':(Fraction(1),Fraction(1),True,True),'diameter':(Fraction(2),Fraction(2),True,True),
            'chord':(Fraction(0),Fraction(2),False,True)}
    left,right=ranges[subject],ranges[object_]
    assumptions=['r > 0','d = 2*r','0 < c <= d']
    if relation=='uniform':
        truth=subject!='chord'
        return {'truth':truth,'equations':assumptions,'claim':SYMBOL[subject]+'(A) = '+SYMBOL[subject]+'(B)',
                'reply':'Tak. Wszystkie te odcinki w jednym okręgu mają tę samą długość.' if truth else 'Nie. Cięciwy jednego okręgu mogą mieć różne długości.',
                'counterexample':None if truth else {'r':'1','first':'1','second':'2','verified':True},'verified':True}
    a,b=(('c1','c2') if subject==object_=='chord' else (SYMBOL[subject],SYMBOL[object_]))
    if factor:
        test=lambda x,y:x==factor*y if relation=='longer' else factor*x==y
        claim=a+' = '+str(factor)+'*'+b if relation=='longer' else str(factor)+'*'+a+' = '+b
        truth=left[0]==left[1] and right[0]==right[1] and test(left[0],right[0])
    else:
        test=lambda x,y:x>y if relation=='longer' else x<y
        claim=a+(' > ' if relation=='longer' else ' < ')+b
        truth=(left[0]>right[1] or left[0]==right[1] and not(left[2] and right[3])) if relation=='longer' else (left[1]<right[0] or left[1]==right[0] and not(left[3] and right[2]))
    witness=None
    if not truth:
        options=lambda key:[Fraction(1,2),Fraction(1),Fraction(2)] if key=='chord' else [ranges[key][0]]
        for x in options(subject):
            for y in options(object_):
                if not test(x,y):
                    witness={'r':'1','left_length':str(x),'right_length':str(y),'verified':True}
                    break
            if witness:break
        if witness is None:raise ValueError('Nie znaleziono sprawdzonego kontrprzykładu; nie rozstrzygam.')
    return {'truth':bool(truth),'equations':assumptions,'claim':claim,'counterexample':witness,'verified':True,
            'reply':'Tak. Zależność wynika z modelu długości w jednym okręgu.' if truth else 'Nie. Podana zależność nie zachodzi dla wszystkich dopuszczalnych długości.'}


def status(artifact=None,control=None):
    artifact=Path(artifact or ARTIFACT);control=Path(control or CONTROL)
    enabled=True
    try:
        if control.exists():enabled=json.loads(control.read_text(encoding='utf-8'))['enabled'] is True
        manifest=json.loads((artifact/'manifest.json').read_text(encoding='utf-8'))
        raw=(artifact/'model.json').read_bytes()
        valid=manifest.get('qualified') is True and hashlib.sha256(raw).hexdigest()==manifest['sha256']
        return {'enabled':enabled,'valid':valid,'active':enabled and valid,'version':manifest.get('version'),
                'report':manifest.get('results'),'scope':'Uczony odczyt porównań promienia, średnicy i cięciwy w jednym okręgu; dokładny nauczyciel zależności długości.'}
    except (OSError,ValueError,KeyError,TypeError):
        return {'enabled':enabled,'valid':False,'active':False,'version':None,'scope':'Czytnik geometrii nie ma zakwalifikowanego modelu.'}


def toggle(enabled,control=None):
    if type(enabled) is not bool:raise ValueError('Wybierz włączenie lub wyłączenie czytnika geometrii.')
    from continuous_learning import atomic
    path=Path(control or CONTROL);path.parent.mkdir(parents=True,exist_ok=True);atomic(path,{'enabled':enabled})
    return status(control=path)


_CACHE={}
def classify(text,artifact=None,control=None):
    artifact=Path(artifact or ARTIFACT)
    s=status(artifact,control)
    if not s['active']:return None
    try:
        f=frame(text);manifest=json.loads((artifact/'manifest.json').read_text(encoding='utf-8'))
        key=(str(artifact.resolve()),manifest['sha256'])
        model=_CACHE.get(key)
        if model is None:
            model=json.loads((artifact/'model.json').read_text(encoding='utf-8'));_CACHE.clear();_CACHE[key]=model
        words=set(re.findall(r'[a-z]+',masked(text)))
        if not words.issubset(model['vocabulary']):return None
        x=features(masked(text))
        if model.get('hidden_weights'):
            x={index:math.tanh(bias+sum(row[i]*v for i,v in x.items()))
               for index,(row,bias) in enumerate(zip(model['hidden_weights'],model['hidden_bias']))}
        logits=[bias+sum(row[i]*v for i,v in x.items()) for row,bias in zip(model['weights'],model['bias'])]
        best=max(range(len(logits)),key=logits.__getitem__);largest=logits[best]
        p=[math.exp(v-largest) for v in logits];confidence=p[best]/sum(p)
        if confidence<.9 or model['labels'][best]!=f['label']:return None
        proof=teach(f)
        return dict(proof,frame={k:f[k] for k in ('subject','relation','object','factor')},confidence=confidence,
                    reader='learned_geometry_relation_reader',learning_version=manifest['version'],semantic_check=True)
    except (ValueError,KeyError,TypeError,IndexError,OverflowError):return None
