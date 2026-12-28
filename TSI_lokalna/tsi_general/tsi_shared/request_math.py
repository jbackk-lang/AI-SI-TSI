"""Read literal mathematical data without dropping range conditions.

Goal/negation selection remains with the concept matrix. This reader only binds
an expression and explicitly supplied lower/upper bounds, in either order.
"""
import re

OP=re.compile(r'\b(?:całk[aęi]|calk[aei]|integral|integrate|pochodn[ąaęe]|derivative|differentiate|równani[ae]|rownani[ae]|equation|solve)\b(?:\s+(?:nieoznaczon[ąa]|oznaczon[ąa]|indefinite|definite))?',re.I)
START=re.compile(r'(?:^|\s)(?:od|from)(?:\s+|$)',re.I)

def read(text,normalise):
    def decode(raw,strict):
        raw=raw.strip().rstrip('?.').strip()
        raw=re.sub(r'^(?:z|of)\s+','',raw,flags=re.I)
        found=list(START.finditer(raw))
        if len(found)>1:return {},True,'Wskaż osobno granice i wzór dla każdej całki.'
        fields={};ranged=bool(found)
        if found:
            mark=found[0];formula=raw[:mark.start()].strip().rstrip(';').strip()
            formula=re.sub(r'\s*(?:w granicach|in the interval|over the interval)\s*$','',formula,flags=re.I).strip()
            rest=raw[mark.end():];ends=re.split(r'(?:^|\s)(?:do|to)(?:\s+|$)',rest,maxsplit=1,flags=re.I)
            lower=ends[0].strip();upper=ends[1].strip() if len(ends)>1 else ''
            if not formula and upper:
                pieces=re.split(r'\s+(?:z|of)\s+',upper,maxsplit=1,flags=re.I)
                if len(pieces)>1:upper,formula=pieces
                elif ':' in upper:upper,formula=upper.split(':',1)
            for key,value in [('lower',lower),('upper',upper)]:
                if value:
                    if re.fullmatch(r'[+-]?\d+,\d+',value):value=value.replace(',','.')
                    parsed=normalise(value)
                    if parsed is None:return fields,True,'Doprecyzuj '+('dolną' if key=='lower' else 'górną')+' granicę całki.'
                    fields[key]=parsed
            raw=formula
        if raw:
            if integral:
                raw=re.sub(r"\s+dx$", "", raw, flags=re.I)
            value=normalise(raw)
            if value is not None:fields['expression']=value
            elif strict or ranged:return fields,ranged,'Nie odczytano całego wzoru i jego warunków. Doprecyzuj zapis.'
        return fields,ranged,None

    header,sep,body=text.partition(':');match=OP.search(header)
    if not match:return {'fields':{},'range_requested':False,'error':None}
    integral=match[0].casefold().startswith(("całk", "calk", "integr"))
    tail=header[match.end():].strip()
    # The colon is optional. When present, ranges can still be in the header.
    a,r1,error=decode(tail,not bool(sep))
    if error:return dict(fields=a,range_requested=r1,error=error)
    if sep:
        b,r2,error=decode(body,True)
        if error:return dict(fields={**a,**b},range_requested=r1 or r2,error=error)
        if any(k in a and a[k]!=v for k,v in b.items()):return dict(fields=a,range_requested=True,error='Podano sprzeczne dane tego samego działania. Wskaż obowiązującą wartość.')
        a.update(b);r1=r1 or r2
    return dict(fields=a,range_requested=r1,error=None)
