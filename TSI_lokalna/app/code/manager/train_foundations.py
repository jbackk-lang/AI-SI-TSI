"""DEV-selected reader. Reserved combinations are examined once, after selection."""
import copy,hashlib,itertools,json,random,re
from pathlib import Path
import torch
from torch import nn
from foundation_reader import Reader,features,LABELS
from physical_units import plain

OUT=Path(__file__).parent/'foundation_artifacts'
DESCRIPTIONS={
'point':([
'Nie ma długości ani szerokości','Nie ma wymiarów','Ma zerowy wymiar','Nie posiada długości','Nie ma rozciągłości','Nie ma ani długości ani szerokości'],[
'oznacza dokładne położenie','wskazuje jedno położenie','wyznacza pojedyncze położenie','określa miejsce na płaszczyźnie','oznacza jedno miejsce','wskazuje miejsce w przestrzeni']),
'line':([
'Nie ma końców','Nie posiada żadnego końca','Ma zero końców','Nie ma początku ani końca','Nie posiada początku i końca','Nie kończy się z żadnej strony'],[
'biegnie prosto bez ograniczenia w obu kierunkach','rozciąga się prosto w dwie strony bez końca','jest nieograniczona w obu kierunkach','w obie strony biegnie prosto bez końca','w dwóch kierunkach jest nieograniczona','prosto rozciąga się bez końca w obie strony']),
'ray':([
'Ma jeden początek','Ma dokładnie jeden koniec','Posiada jeden punkt początkowy','Zaczyna się w jednym punkcie','Ma tylko jeden początek','Z jednej strony jest ograniczona punktem'],[
'biegnie prosto bez końca w jednym kierunku','w drugą stronę biegnie prosto bez końca','jest nieograniczona tylko w jednym kierunku','w jedną stronę rozciąga się prosto bez końca','w drugim kierunku nie ma końca','z drugiej strony nie ma końca']),
'segment':([
'Ma dwa końce','Ma dokładnie dwa końce','Posiada dwa punkty końcowe','Jest ograniczony dwoma punktami','Ma początek i koniec','Z obu stron jest ograniczony punktem'],[
'ma skończoną długość i biegnie prosto','jest prostym fragmentem o skończonej długości','łączy dwa różne punkty najkrótszą drogą','ma skończoną długość między końcami','jego długość jest skończona','między końcami biegnie prosto']),
'angle':([
'Dwie półproste mają wspólny początek','Tworzą go dwie półproste','Dwa ramiona wychodzą z jednego punktu','Jego ramiona to dwie półproste','Dwie półproste wychodzą ze wspólnego punktu','Oba ramiona zaczynają się w jednym punkcie'],[
'opisuje rozwarcie między ramionami','można mierzyć jego rozwarcie w stopniach','jego miarę podaje się w stopniach','ma miarę opisującą obrót między ramionami','opisuje wzajemne rozwarcie ramion','jego miara dotyczy rozwarcia']),
'unknown':([
'Ma dokładnie jeden koniec i dokładnie dwa końce','Ma jednocześnie zero końców i dwa końce','Nie ma długości i ma dodatnią długość','Ma zerowy wymiar i dodatnią długość','Ma dokładnie dwa końce i nie ma żadnego końca','Ma jeden początek i nie ma początku'],[
'warunki dotyczą tego samego obiektu','oba warunki mają zachodzić naraz','wszystkie warunki muszą być jednocześnie spełnione','mowa o jednym obiekcie i jednoczesnych warunkach','oba opisy dotyczą jednej figury naraz','warunki odnoszą się do tej samej figury'])}

def corpus():
    sets={'train':[],'dev':[],'reserved':[]}
    for label,(left,right) in DESCRIPTIONS.items():
        for i,j,order in itertools.product(range(6),range(6),range(2)):
            # All individual phrases occur in training. Whole combinations are held out.
            split='reserved' if (i+j)%6==0 else 'dev' if (i+j)%6==1 else 'train'
            parts=[left[i],right[j]]
            if order:parts.reverse()
            text=parts[0]+'. '+parts[1]+'.'
            sets[split].append({'text':text,'concept':label})
    hashes=[{hashlib.sha256(r['text'].encode()).hexdigest() for r in sets[key]} for key in ('train','dev','reserved')]
    assert not hashes[0]&hashes[1] and not hashes[0]&hashes[2] and not hashes[1]&hashes[2]
    return sets

def evaluate(model,rows):
    model.eval()
    with torch.no_grad():p=model(torch.stack([features(row['text']) for row in rows])).softmax(-1)
    records=[dict(row,predicted=LABELS[int(prob.argmax())],confidence=float(prob.max()),correct=LABELS[int(prob.argmax())]==row['concept']) for row,prob in zip(rows,p)]
    return {'n':len(records),'correct':sum(row['correct'] for row in records),'rows':records}

def main():
    OUT.mkdir(exist_ok=False);torch.set_num_threads(2);torch.manual_seed(16102026);rng=random.Random(16102026)
    sets=corpus();(OUT/'protocol.json').write_text(json.dumps({'selection':'DEV only; final reserved combinations once after selection','sets':sets,'scope':'Controlled elementary descriptions, known phrases recombined; not an unrestricted language benchmark.'},ensure_ascii=False,indent=2),encoding='utf-8')
    model=Reader();x=torch.stack([features(row['text']) for row in sets['train']]);y=torch.tensor([LABELS.index(row['concept']) for row in sets['train']]);optimizer=torch.optim.AdamW(model.parameters(),lr=.003)
    baseline=evaluate(model,sets['dev']);best=None;score=(-1,-1);history=[];selected=0
    for step in range(1,801):
        model.train();ix=rng.sample(range(len(y)),min(64,len(y)));loss=nn.functional.cross_entropy(model(x[ix]),y[ix]);optimizer.zero_grad();loss.backward();optimizer.step()
        if step%50:continue
        dev=evaluate(model,sets['dev']);key=(dev['correct'],sum(row['confidence'] for row in dev['rows'] if row['correct']))
        if key>score:best=copy.deepcopy(model.state_dict());score=key;selected=step
        history.append({'step':step,'dev_correct':dev['correct'],'dev_n':dev['n']});print(json.dumps(history[-1]),flush=True)
    model.load_state_dict(best);dev=evaluate(model,sets['dev']);reserved=evaluate(model,sets['reserved']);qualified=reserved['correct']==reserved['n'] and dev['correct']==dev['n']
    checkpoint=OUT/'reader.pt';torch.save(best,checkpoint)
    report={'baseline_dev':baseline['correct'],'dev':dev,'reserved':reserved,'history':history,'selected_step':selected,'qualified':qualified,'neural_training':True,'scope':'Known phrases in withheld combinations; no claim of understanding arbitrary geometry problems.'}
    known_words=sorted({word for row in sets['train'] for word in re.findall(r'[a-z0-9]+',plain(row['text']))})
    (OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');(OUT/'manifest.json').write_text(json.dumps({'qualified':qualified,'sha256':hashlib.sha256(checkpoint.read_bytes()).hexdigest(),'selected_step':selected,'known_words':known_words,'scope':report['scope']},indent=2),encoding='utf-8')
    print(json.dumps({'dev':[dev['correct'],dev['n']],'reserved':[reserved['correct'],reserved['n']],'qualified':qualified}),flush=True)

if __name__=='__main__':main()
