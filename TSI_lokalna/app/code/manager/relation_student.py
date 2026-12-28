"""Learned, permutation-invariant table reader; exact arithmetic stays in the teacher."""
import hashlib
import json
import re
import itertools
from functools import lru_cache
from pathlib import Path
import torch
from torch import nn
from physical_units import parse_unit,plain,UnitError
from relations import MODELS,UNITS,schema
from physical_units import typed_factor

MODELS_LIST=list(MODELS)+['unsupported']
ROLES=sorted({key for model in MODELS.values() for key in model['fields']})+['unknown']
WIDTH=512

def features(row):
    label=row.get('label','')
    unit=str(row.get('unit','')).strip()
    unknown=str(row.get('value','')).strip()==''
    if not isinstance(label,str) or not 1<=len(label.strip())<=120:raise ValueError('Nazwa wielkości musi mieć 1–120 znaków.')
    return _features_cached(label,unit,unknown).clone()

@lru_cache(maxsize=8192)
def _features_cached(label,unit,unknown):
    if not isinstance(label,str) or not 1<=len(label.strip())<=120:raise ValueError('Nazwa wielkości musi mieć 1–120 znaków.')
    text=plain(label);vector=torch.zeros(WIDTH+9)
    tokens=re.findall(r'[a-z]+',text)
    parts=['w:'+token for token in tokens]
    for token in tokens:
        token='^'+token+'$'
        parts.extend('c:'+token[start:start+size] for size in (3,4) for start in range(max(0,len(token)-size+1)))
    for part in parts:
        digest=hashlib.blake2b(part.encode(),digest_size=8).digest();index=int.from_bytes(digest[:4],'little')%WIDTH
        vector[index]+=1 if digest[4]%2 else -1
    vector[:WIDTH]/=max(1,float(vector[:WIDTH].norm()))
    special={'szt.':(0,)*7,'szt':(0,)*7,'tuzin':(0,)*7,'PLN':(0,)*7,'gr':(0,)*7,'EUR':(0,)*7,'USD':(0,)*7}
    if unit in special:dimensions=special[unit];vector[-2]=1 if unit in ('PLN','gr','EUR','USD') else -1
    else:dimensions=parse_unit(unit).dimensions
    vector[WIDTH:WIDTH+7]=torch.tensor(dimensions,dtype=torch.float32)/3
    vector[-1]=1 if unknown else 0
    return vector

def batch(records):
    tensors=[];masks=[]
    for record in records:
        rows=record['rows']
        if not isinstance(rows,list) or not 2<=len(rows)<=6:raise ValueError('Podaj od 2 do 6 wierszy: nazwa, wartość, jednostka; szukana wartość pozostaje pusta.')
        x=torch.stack([features(row) for row in rows]);padding=6-len(rows)
        tensors.append(torch.cat([x,torch.zeros(padding,WIDTH+9)]));masks.append([True]*len(rows)+[False]*padding)
    return torch.stack(tensors),torch.tensor(masks)

class RelationStudent(nn.Module):
    def __init__(self):
        super().__init__()
        self.row=nn.Sequential(nn.Linear(WIDTH+9,128),nn.ReLU(),nn.Linear(128,96),nn.ReLU())
        self.context=nn.Sequential(nn.Linear(192,128),nn.ReLU())
        self.family=nn.Linear(128,len(MODELS_LIST))
        self.binding=nn.Sequential(nn.Linear(224,96),nn.ReLU(),nn.Linear(96,len(ROLES)))
    def forward(self,x,mask):
        rows=self.row(x);mean=(rows*mask[:,:,None]).sum(1)/mask.sum(1)[:,None]
        maximum=rows.masked_fill(~mask[:,:,None],-1e4).amax(1)
        context=self.context(torch.cat([mean,maximum],-1))
        return self.family(context),self.binding(torch.cat([rows,context[:,None,:].expand(-1,6,-1)],-1))

def predict(model,records):
    model.eval()
    with torch.no_grad():
        x,mask=batch(records);family,binding=model(x,mask);fp=family.softmax(-1);bp=binding.softmax(-1)
    return [{'model':MODELS_LIST[int(f.argmax())],'confidence':float(f.max()),'roles':[ROLES[int(p.argmax())] for p in b[:len(record['rows'])]],'role_confidences':[float(p.max()) for p in b[:len(record['rows'])]]} for record,f,b in zip(records,fp,bp)]

def constrained_predict(model,records):
    """Neural scores ranked only over injective, dimension-compatible bindings."""
    model.eval();results=[]
    with torch.no_grad():
        x,mask=batch(records);families,bindings=model(x,mask)
        family_log=families.log_softmax(-1);binding_log=bindings.log_softmax(-1)
    raw=predict(model,records)
    for n,record in enumerate(records):
        rows=record['rows'];candidates=[]
        for family in MODELS:
            kinds=('length','area','volume','time','mass','count','money','scalar') if family in ('sum','ratio') else ('mass',)
            for quantity_kind in kinds:
                fields=schema(family,quantity_kind)['fields'];keys=list(fields)
                if len(rows)>len(keys):continue
                compatible=[]
                for row in rows:
                    possible=set()
                    declared={role for role,field in fields.items() if plain(row['label'].strip()) in (plain(field['label']),plain(field['en']))}
                    for role,field in fields.items():
                        if declared and role not in declared:continue
                        try:typed_factor(row['unit'],field['kind'],UNITS);possible.add(role)
                        except UnitError:pass
                    compatible.append(possible)
                for roles in itertools.permutations(keys,len(rows)):
                    if any(role not in compatible[i] for i,role in enumerate(roles)):continue
                    # Specialisations require their distinguishing observed quantity.
                    if family=='rectangle_difference' and 'difference' not in roles:continue
                    if family=='ratio' and 'ratio' not in roles:continue
                    score=float(family_log[n,MODELS_LIST.index(family)])+sum(float(binding_log[n,i,ROLES.index(role)]) for i,role in enumerate(roles))
                    candidates.append({'model':family,'roles':list(roles),'quantity_kind':quantity_kind,'score':score})
        unsupported_score=float(family_log[n,-1])+sum(float(binding_log[n,i,-1]) for i in range(len(rows)))
        candidates.append({'model':'unsupported','roles':['unknown']*len(rows),'score':unsupported_score})
        probabilities=torch.tensor([c['score'] for c in candidates],dtype=torch.float64).softmax(0)
        best=int(probabilities.argmax());chosen=candidates[best]
        role_probabilities=[sum(float(probabilities[j]) for j,c in enumerate(candidates) if c['roles'][i]==role) for i,role in enumerate(chosen['roles'])]
        alternatives=[candidates[int(i)]|{'confidence':float(probabilities[int(i)])} for i in probabilities.argsort(descending=True)[:3]]
        results.append(chosen|{'confidence':float(probabilities[best]),'role_confidences':role_probabilities,'raw':raw[n],'decoding':'neural_scores_with_declared_names_dimensions_and_unique_bindings','alternatives':alternatives})
    return results

def run_student(request,*,_manifest=None):
    torch.set_num_threads(1)
    manifest=Path(_manifest) if _manifest is not None else Path(__file__).with_name('relation_student_manifest.json')
    if not manifest.is_file():raise ValueError('Uczony moduł relacji nie został jeszcze zatwierdzony.')
    spec=json.loads(manifest.read_text(encoding='utf-8'));checkpoint=manifest.parent/spec['checkpoint']
    if spec.get('model_ids')!=MODELS_LIST or spec.get('role_ids')!=ROLES or spec.get('feature_width')!=WIDTH:raise ValueError('Zmieniono schemat wielkości; moduł relacji wymaga ponownego treningu.')
    if not checkpoint.resolve().is_relative_to(manifest.parent.resolve()) or hashlib.sha256(checkpoint.read_bytes()).hexdigest()!=spec['sha256']:raise ValueError('Niezgodna suma uczonego modułu.')
    rows=request.get('rows');record={'rows':rows}
    # Unit errors identify the original row before neural inference.
    try:x,mask=batch([record])
    except UnitError as error:
        original=next((row for row in rows if str(row.get('unit','')).strip()==error.text),{})
        return {'task':'relations','model':'student','status':'invalid_input','learned_inference':False,'solutions':[],'issues':[{'field':'rows','label':original.get('label','Jednostka w tabeli'),'value':str(original.get('value','')),'input':error.text,'message':str(error)}]}
    duplicate_names={plain(row['label'].strip()) for row in rows if sum(plain(other['label'].strip())==plain(row['label'].strip()) for other in rows)>1}
    if duplicate_names:
        issues=[{'field':'rows','label':row['label'],'input':(str(row.get('value','')) or '(szukana wartość)')+' '+row['unit'],'message':'TSI nie rozstrzyga roli powtarzającej się nazwy. Określ, co oznacza ta konkretna wartość, np. pierwszy składnik, drugi składnik lub suma.'} for row in rows if plain(row['label'].strip()) in duplicate_names]
        return {'task':'relations','model':'student','status':'needs_input','learned_inference':False,'solutions':[],'issues':issues}
    model=RelationStudent();cp=torch.load(checkpoint,map_location='cpu',weights_only=True);model.load_state_dict(cp['weights'])
    prediction=constrained_predict(model,[record])[0]
    prediction['input_labels']=[row['label'] for row in rows]
    response={'task':'relations','model':'student','status':'needs_input','solutions':[],'learned_inference':True,'prediction':prediction,'issues':[]}
    if prediction['model']=='unsupported' or prediction['confidence']<spec.get('constrained_threshold',.9):
        issues=[]
        for index,row in enumerate(rows):
            options={candidate['roles'][index] for candidate in prediction['alternatives'] if candidate['confidence']>=.05}
            if len(options)>1:
                names={MODELS[candidate['model']]['fields'][candidate['roles'][index]]['label'] for candidate in prediction['alternatives'] if candidate['model'] in MODELS and candidate['confidence']>=.05}
                issues.append({'field':'rows','label':row['label'],'input':(str(row.get('value','')) or '(szukana wartość)')+' '+row['unit'],'message':'TSI nie rozstrzyga przypisania: '+', '.join(sorted(names or options))+'. Doprecyzuj nazwę tej wielkości albo wybierz model i niewiadomą ręcznie.'})
        return response|{'issues':issues or [{'field':'rows','label':row['label'],'message':'TSI nie potwierdza roli tej pozycji w obsługiwanych modelach. Doprecyzuj nazwę wielkości lub wybierz zależność ręcznie.','input':(str(row.get('value','')) or '(szukana wartość)')+' '+row['unit']} for row in rows]}
    target_rows=[i for i,row in enumerate(rows) if str(row.get('value','')).strip()=='']
    family=prediction['model'];roles=prediction['roles']
    if len(target_rows)!=1:
        return response|{'issues':[{'field':'rows','label':'Szukane wartości','message':'Pozostaw pustą wartość dokładnie jednej wielkości. Te pola mają obecnie pustą wartość:','input':'; '.join(rows[index]['label'] for index in target_rows) or '(żadne)'}]}
    if len(set(roles))!=len(roles) or any(role not in MODELS[family]['fields'] for role in roles):
        return response|{'issues':[{'field':'rows','message':'Wskaż dokładnie jedną szukaną wartość (puste pole). Każda nazwa musi oznaczać inną wielkość wybranego modelu.','input':'; '.join(str(row.get('label','')) for row in rows)}]}
    from relations import solve_relation
    target_index=target_rows[0]
    quantity_kind=request.get('quantity_kind',prediction.get('quantity_kind','mass'))
    if family in ('sum','ratio') and 'quantity_kind' not in request:
        from physical_units import KINDS
        for role,row in zip(roles,rows):
            if MODELS[family]['fields'][role]['kind']!='quantity':continue
            unit=row['unit']
            if unit in ('PLN','gr','EUR','USD'):quantity_kind='money'
            elif unit in ('szt.','szt','tuzin'):quantity_kind='count'
            else:
                dimensions=parse_unit(unit).dimensions
                quantity_kind=next((kind for kind in ('length','area','volume','time','mass') if KINDS[kind]==dimensions),'scalar')
            break
    result=solve_relation({'model':family,'target':roles[target_index],'givens':{role:{'value':row['value'],'unit':row['unit']} for index,(role,row) in enumerate(zip(roles,rows)) if index!=target_index},'output_unit':request.get('output_unit') or rows[target_index]['unit'],'quantity_kind':quantity_kind})
    result.update({'learned_inference':True,'prediction':prediction,'student_scope':'Uczony dodatkowy moduł menedżera TSI rozpoznaje rodzinę i wiązania tabeli. Wynik liczbowy wyznacza i sprawdza dokładny solver. Rozpoznanie sieci wymaga oceny użytkownika.'})
    for issue in result.get('issues',[]):
        if issue.get('field') in roles:
            source=rows[roles.index(issue['field'])]
            issue['label']=source['label']
    return result
