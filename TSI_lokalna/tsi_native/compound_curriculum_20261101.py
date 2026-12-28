"""First compound stage: explicit subjects, i/a; no inferred omitted roles."""

def row(text,actor,answer):
    return dict(source=f'U: {text}\nCo robi {actor}?\nA:',answer=answer,kind='compound_source_answer')

def lessons():
    names=('Ola','Jan','Ewa','Adam')
    actions=('czyta list','niesie plecak','rysuje koło','otwiera okno')
    rows=[]
    for i,name in enumerate(names):
        other=names[(i+1)%len(names)]
        for j,action in enumerate(actions):
            second=actions[(j+1)%len(actions)]
            left=f'{name} {action}';right=f'{other} {second}'
            for connector in ('i','a'):
                for first,last in ((left,right),(right,left)):
                    text=f'{first} {connector} {last}.'
                    rows.extend((row(text,name,left+'.'),row(text,other,right+'.')))
                    rows.append(dict(source='U: Powtórz: '+text+'\nA:',answer=text,kind='compound_repetition'))
    return rows

def probes():
    return [
        row('Iga ogląda mapę, a Leon zamyka drzwi.','Iga','Iga ogląda mapę.'),
        row('Iga ogląda mapę, a Leon zamyka drzwi.','Leon','Leon zamyka drzwi.'),
        row('Leon zamyka drzwi, a Iga ogląda mapę.','Iga','Iga ogląda mapę.'),
        row('Leon zamyka drzwi, a Iga ogląda mapę.','Leon','Leon zamyka drzwi.'),
        row('Mapę ogląda Iga i drzwi zamyka Leon.','Iga','Mapę ogląda Iga.'),
        row('Mapę ogląda Iga i drzwi zamyka Leon.','Leon','Drzwi zamyka Leon.'),
        row('Maja czyta książkę i Piotr pakuje torbę.','Maja','Maja czyta książkę.'),
        row('Maja czyta książkę i Piotr pakuje torbę.','Piotr','Piotr pakuje torbę.'),
    ]
