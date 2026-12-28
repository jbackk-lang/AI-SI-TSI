"""Explicit, inspectable meanings. Supervised vocabulary, not neural NLU."""
import json,re,os,tempfile
from pathlib import Path
from physical_units import plain

PATH=Path(__file__).with_name('meaning_lexicon.json')

def read(path=None):
    return json.loads(Path(path or PATH).read_text(encoding='utf-8'))

def pattern(concept,path=None):
    forms=read(path)['concepts'][concept]['forms']
    return r'\b(?:'+'|'.join(re.escape(plain(word)) for word in sorted(forms,key=len,reverse=True))+r')\b'

def explain(text,path=None):
    normalized=plain(text);result=[]
    for key,entry in read(path)['concepts'].items():
        for match in re.finditer(pattern(key,path),normalized):
            result.append({'concept':key,'meaning':entry['meaning'],'text':text[match.start():match.end()],'start':match.start(),'end':match.end()})
    return sorted(result,key=lambda row:(row['start'],row['end']))

def stats(path=None):
    data=read(path)['concepts']
    return {'concepts':len(data),'written_forms':len({plain(word) for entry in data.values() for word in entry['forms']}),'method':'explicit_supervised_meanings','unrestricted_language_understanding':False}

def teach(concept,forms,meaning_source,path=None):
    """Add explicitly taught forms; refuse guessed meanings and collisions.

    This expands a known concept, never invents a new mathematical operation.
    New concepts need their own implementation and independent tests.
    """
    path=Path(path or PATH);data=read(path)
    if concept not in data['concepts']:raise ValueError('Nieznane pojęcie: potrzebna definicja i obsługa znaczenia.')
    if not isinstance(meaning_source,str) or not meaning_source.strip():raise ValueError('Wymagane źródło znaczenia.')
    if not isinstance(forms,list) or not forms:raise ValueError('Podaj formy słowa.')
    for form in forms:
        if not isinstance(form,str) or not re.fullmatch(r'[^\W\d_]+(?: [^\W\d_]+)*',form,re.UNICODE) or len(form)>60:raise ValueError('Nieprawidłowa forma słowa.')
        for other,entry in data['concepts'].items():
            if other!=concept and plain(form) in {plain(word) for word in entry['forms']}:raise ValueError('Forma ma już inne znaczenie: '+other)
        if concept in ('top','bottom'):
            from box_semantics import FACES
            for other,expression in FACES.items():
                if other!=concept and re.fullmatch(expression,plain(form)):raise ValueError('Forma pasuje do istniejącej reguły innej części: '+other)
    entry=data['concepts'][concept]
    additions=[form for form in forms if plain(form) not in {plain(word) for word in entry['forms']}]
    entry['forms']+=additions
    data.setdefault('lessons',[]).append({'concept':concept,'forms':additions,'source':meaning_source,'method':'explicit_supervised_assignment'})
    # Atomic write: failed validation cannot damage the active dictionary.
    temporary=None
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,delete=False,suffix='.tmp') as stream:
            temporary=stream.name;json.dump(data,stream,ensure_ascii=False,indent=2)
        os.replace(temporary,path)
    finally:
        if temporary and os.path.exists(temporary):os.unlink(temporary)
    return {'added':additions,**stats(path)}

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--concept');parser.add_argument('--forms',nargs='+');parser.add_argument('--source');args=parser.parse_args()
    print(json.dumps(teach(args.concept,args.forms,args.source) if args.concept else stats(),ensure_ascii=False,indent=2))
