"""Fresh fixed paraphrases; one evaluation, no tuning on this audit."""
from pathlib import Path
import json
from trig_reader import classify

ROWS=[
('W liczniku jest przyprostokątna przeciwległa do kąta. W mianowniku stoi przeciwprostokątna.','sin'),
('W mianowniku stoi przeciwprostokątna. W liczniku jest przyprostokątna przy kącie.','cos'),
('Licznik to przyprostokątna naprzeciw kąta. Dzielimy przez przyprostokątną przyległą do kąta.','tan'),
('Mianownik to przyprostokątna naprzeciw kąta. W liczniku jest przyprostokątna przy kącie.','cot'),
('Jest jedną z przyprostokątnych. Znajduje się naprzeciw wybranego kąta ostrego.','opposite'),
('To przyprostokątna przy wybranym kącie ostrym.','adjacent'),
('Jest najdłuższym bokiem w trójkącie prostokątnym.','hypotenuse'),
('W trójkącie prostokątnym bok nie ma końca w wierzchołku kąta prostego.','hypotenuse'),
('Licznik to długość przyprostokątnej naprzeciw kąta. Mianownik to długość przeciwprostokątnej.','sin'),
('Licznik to długość przyprostokątnej przy kącie. Mianownik to długość przeciwprostokątnej.','cos'),
('Dzielimy przez przyprostokątną przy kącie. Licznikiem jest bok naprzeciw kąta ostrego.','tan'),
('Dzielimy przez przyprostokątną naprzeciw kąta. Licznikiem jest bok przy kącie ostrym.','cot')]

def main():
    artifact=Path(__file__).parent/'trig_artifacts_v2';out=artifact/'fresh_paraphrases.json'
    if out.exists():raise RuntimeError('Audyt wykonuje się raz; nie stroić na jego wynikach.')
    protocol=json.loads((artifact/'protocol.json').read_text(encoding='utf-8'));seen={r['text'].lower() for group in protocol['sets'].values() for r in group};assert not seen&{text.lower() for text,_ in ROWS}
    records=[]
    for text,expected in ROWS:
        result=classify(text,artifact);records.append({'text':text,'expected':expected,'result':result,'correct':result.get('status')=='recognized' and result.get('concept')==expected})
    correct=sum(row['correct'] for row in records);out.write_text(json.dumps({'correct':correct,'n':len(records),'rows':records,'scope':'One-shot new paraphrases within the elementary right-triangle course; no unrestricted NLU claim.'},ensure_ascii=False,indent=2),encoding='utf-8')
    manifest=json.loads((artifact/'manifest.json').read_text());manifest['synthetic_qualified']=manifest['qualified'];manifest['fresh_correct']=correct;manifest['fresh_n']=len(records);manifest['qualified']=manifest['qualified'] and correct==len(records);(artifact/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print(json.dumps({'fresh_correct':correct,'fresh_n':len(records),'activated':manifest['qualified']}),flush=True)
if __name__=='__main__':main()
