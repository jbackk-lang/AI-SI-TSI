"""Explicit mathematical requests routed to existing local verified tools."""
import re
from functools import lru_cache
from pathlib import Path

@lru_cache(maxsize=1)
def unit_morphology():
    from polish_matrices import PolishMatrices
    return PolishMatrices(Path(__file__).parent)

@lru_cache(maxsize=256)
def resolve_unit(text):
    from physical_units import parse_unit,UnitError,REGISTRY,ALIASES,plain
    try:return parse_unit(text),text
    except UnitError:pass
    # Resolve inflected names through the existing dictionary, retaining exact SI case.
    from offline_dictionary import OfflineDictionary
    dictionary=OfflineDictionary(Path(__file__).parent)
    def word(match):
        raw=match[0]
        if raw in REGISTRY or raw.casefold() in ('na','per'):return raw
        english_time={'minute':'min','minutes':'min','second':'s','seconds':'s','hour':'h','hours':'h'}
        if raw.casefold() in english_time:return english_time[raw.casefold()]
        if plain(raw) in ALIASES:return ALIASES[plain(raw)]
        candidates={ALIASES[plain(row['word'])] for row in dictionary.lookup(raw) if plain(row.get('word','')) in ALIASES}
        if not candidates:
            candidates.update(ALIASES[plain(row['lemma'])] for row in unit_morphology().lookup(raw) if row.get('known') and plain(row.get('lemma','')) in ALIASES)
        if not candidates and raw.isascii():
            # Restore one omitted Polish diacritic only when the dictionary
            # confirms a unique existing unit name; this is not fuzzy matching.
            accents={'a':'ą','c':'ć','e':'ę','l':'ł','n':'ń','o':'ó','s':'ś','z':'źż'}
            for index,char in enumerate(raw[:30]):
                for accented in accents.get(char,''):
                    spelling=raw[:index]+accented+raw[index+1:]
                    candidates.update(ALIASES[plain(row['word'])] for row in dictionary.lookup(spelling) if plain(row.get('word','')) in ALIASES)
        return next(iter(candidates)) if len(candidates)==1 else raw
    normalized=re.sub(r'[^\W\d_]+',word,text)
    return parse_unit(normalized),normalized

def conversion(app,text,data,session):
    if data.get('use_material') or data.get('files') or data.get('paths'):return None
    en=data.get('response_language')=='en'
    lead=re.match(r'(?i)^\s*(?:(?:proszę|prosze|please)\s+)?(?:przelicz|zamień|zamien|convert)\s+',text)
    if not lead:return None
    body=text[lead.end():].strip().rstrip('?.! ')
    m=re.fullmatch(r'(-?\d{1,12}(?:[.,]\d{1,9}|/\d{1,12})?)\s*(.+)',body,re.S)
    if not m:
        if not re.search(r'(?i)przelicz',lead[0]):return None
        return dict(status='needs_clarification',answer='Give a number, a source unit and a target unit, e.g. convert 2.5 km to m.' if en else 'Podaj liczbę, jednostkę źródłową i docelową, np. przelicz 2,5 km na m.',missing=['conversion_arguments'])
    from tsi_shared.goal_tools import ensure_math
    ensure_math()
    from physical_units import convert,parse_unit,UnitError
    candidates=[];compatible=[];splits=list(re.finditer(r'\s+(?:na|to|into)\s+',m[2],re.I))
    for split in splits:
        source=m[2][:split.start()].strip();target=m[2][split.end():].strip()
        try:a,source=resolve_unit(source);b,target=resolve_unit(target)
        except UnitError:continue
        candidates.append((source,target))
        if a.dimensions==b.dimensions:compatible.append((source,target))
    if compatible:candidates=compatible
    if len(candidates)>1:return dict(status='needs_clarification',answer='Specify the source and target units unambiguously.' if en else 'Doprecyzuj jednostkę źródłową i docelową.',missing=['unambiguous_unit_pair'])
    if candidates:source,target=candidates[0]
    elif len(splits)==1:
        source=m[2][:splits[0].start()].strip();target=m[2][splits[0].end():].strip()
    else:return dict(status='needs_clarification',answer='Separate the source and target units with “to”.' if en else 'Oddziel jednostkę źródłową i docelową słowem „na”.',missing=['unit_pair'])
    request=dict(value=m[1],from_unit=source,to_unit=target)
    result=convert(request)
    if result['status']!='solved':
        issues=result.get('issues',[])
        labels={'from_unit':'the source unit','to_unit':'the target unit','value':'the numeric value','relative_basis':'the ratio basis'}
        answer=('Conversion rejected. Check '+', '.join(dict.fromkeys(labels.get(i.get('field'),i.get('field','input')) for i in issues))+'.') if en else '\n'.join(i['message'] for i in issues)
        return dict(status='needs_clarification',answer=answer,missing=[i['field'] for i in issues],conversion_request=request,conversion_result=result)
    value=result['solutions'][0]['exact']
    return dict(status='calculated',answer=f'{m[1]} {source} = {value} {target}',conversion_request=request,conversion_result=result,
                execution_record=dict(schema='tsi.unit-conversion/1',request=request,exact=value,target_unit=target,verified=True))

def equation_audit(app,text,data,session):
    if data.get('use_material') or data.get('files') or data.get('paths'):return None
    from request_contract import fold
    match=re.fullmatch(r'(?is)\s*(?:(?:proszę|prosze|please)\s+)?(audyt|audit|sprawdź|sprawdz|check)\b([^:\n]*)(?::\s*|\n)(.*)',text)
    if not match:return None
    head=fold(match[2].replace('≠','!=').replace('≥','>=').replace('≤','<=')).strip();en=data.get('response_language')=='en'
    if not re.search(r'\b(?:rownan\w*|rownowaznosc\w*|krok\w*|tozsamosc\w*|equations?|steps?|identity)\b',head) and head:return None
    mode='identity' if re.search(r'tozsamosc|identity',head) else 'steps'
    qualifier=re.sub(r'\b(?:rownan\w*|rownowaznosc\w*|krok\w*|tozsamosc\w*|equations?|steps?|identity|the)\b','',head).strip()
    qualifier=re.sub(r'^(?:dla|for)\s+','',qualifier).replace('≠','!=').replace('≥','>=').replace('≤','<=')
    compact=re.sub(r'\s+','',qualifier)
    domains={'':'real','x!=0':'nonzero','x>0':'positive','x>=0':'nonnegative','wliczbachrzeczywistych':'real','overthereals':'real','overrealnumbers':'real','wliczbachcalkowitych':'integers','overintegers':'integers'}
    if compact not in domains:
        return dict(status='needs_clarification',answer='Specify a supported domain: real numbers, integers, x≠0, x>0 or x≥0.' if en else 'Doprecyzuj dziedzinę: liczby rzeczywiste, całkowite, x≠0, x>0 albo x≥0.',missing=['audit_domain'])
    domain=domains[compact]
    if data.get('audit_domain'):
        if data['audit_domain'] not in ('real','integers','nonzero','positive','nonnegative') or compact and data['audit_domain']!=domain:
            return dict(status='needs_clarification',answer='The supplied domains conflict or are unsupported.' if en else 'Podane dziedziny są sprzeczne albo nieobsługiwane.',missing=['audit_domain'])
        domain=data['audit_domain']
    request=dict(operation='academic',task='audit',mode=mode,domain=domain,steps=match[3].strip())
    try:result=app.worker(request)
    except ValueError as error:
        return dict(status='needs_clarification',answer=('Audit could not be completed. Check the equations and their syntax.' if en else 'Nie można ukończyć audytu. '+str(error)),missing=['valid_audit_steps'],audit_error=str(error))
    decision=result['status'];first=result.get('first_invalid_step')
    if decision=='confirmed':answer=('The identity holds in the specified domain.' if mode=='identity' else 'The equation steps have equal solution sets in the specified domain.') if en else ('Tożsamość zachodzi w zadanej dziedzinie.' if mode=='identity' else 'Kroki mają jednakowe zbiory rozwiązań w zadanej dziedzinie.')
    elif decision=='refuted':answer=('First invalid step: ' if en else 'Pierwszy błędny krok: ')+str(first)+'.'
    else:answer='The available checks did not establish equivalence.' if en else 'Dostępne kontrole nie rozstrzygnęły równoważności.'
    answer+=('\nDomain: ' if en else '\nDziedzina: ')+result['domain']
    for row in result['records']:
        if row['status']!='refuted':continue
        for key,pl,eng in [('lost_solutions','Utracone rozwiązania: ','Lost solutions: '),('introduced_solutions','Dodane rozwiązania: ','Introduced solutions: ')]:
            if row.get(key) and row[key]!='EmptySet':answer+='\n'+(eng if en else pl)+row[key]
        if row.get('counterexample'):answer+='\n'+('Counterexample: x = ' if en else 'Kontrprzykład: x = ')+row['counterexample']['x']
        break
    return dict(status='equation_audit',answer=answer,audit_result=result,first_invalid_step=first,
                execution_record=dict(schema='tsi.equation-audit/1',request=request,decision=decision,first_invalid_step=first))

def route(app,text,data,session):
    from answer_roles import equation_followup
    followup=equation_followup(app,text,data,session)
    if followup is not None:return followup
    converted=conversion(app,text,data,session)
    if converted is not None:return converted
    from compound_math import route as compound_route
    composed=compound_route(app,text,data,session)
    return composed if composed is not None else equation_audit(app,text,data,session)
