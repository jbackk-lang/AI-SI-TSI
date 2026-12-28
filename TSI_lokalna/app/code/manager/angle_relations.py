"""Exact generic predicates plus a separately trained relation-name reader.

The neural part does not compute determinants, dot products or unit conversions.
"""
import hashlib,json,re
from pathlib import Path
import sympy as s
import torch
from torch import nn
from geometry_foundations import point,number,verify

ROOT=Path(__file__).parent
LABELS=['zerowy','ostry','prosty','rozwarty','półpełny','wklęsły','pełny','parallel','coincident','perpendicular','intersecting','invalid']

def degrees(value,unit='deg'):
    unit=str(unit).strip().lower()
    if unit in ('deg','°','stopnie','stopień','stopni'):return number(value)
    if unit in ('gon','grad','grady'):return number(value)*s.Rational(9,10)
    if unit not in ('rad','radian','radiany'):raise ValueError('Jednostka kąta: deg, °, rad albo gon.')
    text=str(value).strip().replace('π','pi').replace(',','.').replace(' ','')
    if len(text)>60:raise ValueError('Zbyt długi zapis kąta.')
    match=re.fullmatch(r'(?P<num>-?(?:\d{1,8}(?:\.\d{1,6})?)?)\*?pi(?:/(?P<den>\d{1,8}))?',text)
    if match:
        numerator=match['num'];num=-1 if numerator=='-' else 1 if numerator=='' else number(numerator);den=int(match['den'] or '1')
        if den==0:raise ValueError('Mianownik nie może być zerem.')
        return s.Rational(num,den)*180
    return number(text)*180/s.pi

def sign(value):return float(s.sign(value))

def predicates(request):
    task=request.get('task');x=[0.]*11
    if task=='angle':
        angle=degrees(request.get('value',request.get('degrees')),request.get('unit','deg'));x[0]=1;x[2]=max(-2,min(2,float(angle/360)))
        x[3:7]=[sign(angle-edge) for edge in (0,90,180,360)];x[10]=float(bool(0<=angle<=360))
    elif task=='line_relation':
        x[1]=1;a,b,c,d=[point(request.get(key)) for key in ('a','b','c','d')];u=(b[0]-a[0],b[1]-a[1]);v=(d[0]-c[0],d[1]-c[1]);x[10]=float(u!=(0,0) and v!=(0,0))
        x[7]=float(u[0]*v[1]-u[1]*v[0]==0);x[8]=float(u[0]*v[0]+u[1]*v[1]==0);x[9]=float((c[0]-a[0])*u[1]-(c[1]-a[1])*u[0]==0)
    else:raise ValueError('Wybierz kąt albo wzajemne położenie prostych.')
    return torch.tensor(x,dtype=torch.float32)

def teacher(request):
    if request.get('task')=='angle':
        a=degrees(request.get('value',request.get('degrees')),request.get('unit','deg'))
        if not 0<=a<=360:return 'invalid'
        return 'zerowy' if a==0 else 'ostry' if a<90 else 'prosty' if a==90 else 'rozwarty' if a<180 else 'półpełny' if a==180 else 'wklęsły' if a<360 else 'pełny'
    try:return verify(request)['result']
    except ValueError:return 'invalid'

class RelationReader(nn.Module):
    def __init__(self):super().__init__();self.layers=nn.Sequential(nn.Linear(11,48),nn.Tanh(),nn.Linear(48,len(LABELS)))
    def forward(self,x):return self.layers(x)

def run(request):
    artifact=ROOT/'angle_relation_artifacts';manifest=json.loads((artifact/'manifest.json').read_text(encoding='utf-8'))
    if request.get('action')=='report':
        report=json.loads((artifact/'report.json').read_text(encoding='utf-8'))
        return {key:report[key] for key in ('qualified','baseline_dev','dev_correct','dev_n','reserved_correct','reserved_n','dev_unique_n','dev_unique_correct','reserved_unique_n','reserved_unique_correct','scope')}
    if not manifest['qualified']:return {'status':'not_qualified'}
    checkpoint=artifact/'reader.pt'
    if hashlib.sha256(checkpoint.read_bytes()).hexdigest()!=manifest['sha256']:raise ValueError('Niezgodna suma kontrolna czytnika relacji.')
    x=predicates(request);model=RelationReader();model.load_state_dict(torch.load(checkpoint,map_location='cpu',weights_only=True));model.eval()
    with torch.no_grad():probabilities=model(x[None,:]).softmax(-1)[0]
    confidence,index=probabilities.max(0);predicted=LABELS[int(index)];expected=teacher(request);accepted=predicted==expected and float(confidence)>=.9 and expected!='invalid'
    return {'status':'verified' if accepted else 'needs_clarification','predicted':predicted,'teacher':expected,'agrees':predicted==expected,'confidence':float(confidence),'degrees':str(degrees(request.get('value',request.get('degrees')),request.get('unit','deg'))) if request['task']=='angle' else None,'method':'trained_relation_reader_on_exact_predicates_with_teacher_check','scope':'Narzędzie wyznacza jednostki i cechy geometryczne; sieć przypisuje nazwę relacji. To nie jest uczenie języka ani samodzielne odkrycie geometrii.'}
