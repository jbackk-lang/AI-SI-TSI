from pathlib import Path
import json,hashlib
W=Path(__file__).resolve().parent;O=W/'open-dialogue-2026-10-21';R=O/'run-v2'
p=R/'report.json';r=json.loads(p.read_text(encoding='utf-8'))
reg=json.loads((R/'regression.json').read_text(encoding='utf-8'))
r['accepted_for_further_evaluation']=False
r['deployment_decision']='REJECTED'
r['reasons']=['Historical definition generation regressed from 16/16 to 6/16 despite proxy NLL guard.','All eight inspected new dialogue outputs failed task relevance or coherent language; seven are the residue S2].']
r['historical_regression']={k:{'correct':v['correct'],'total':v['total']} for k,v in reg.items()}
r['manual_dialogue_review']={'passed':0,'total':8,'criterion':'Answers must address the question, be coherent Polish, preserve supplied facts and not output isolated source labels.','file':'all-dialogue-outputs.json'}
r['dataset_sha256']=hashlib.sha256((O/'curated.json').read_bytes()).hexdigest()
p.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
note='''# Wynik treningu rozmów — 21.10.2026

Oczyszczono zewnętrzne rozmowy OpenAssistant i dodano autorskie przykłady nauczania. Zbiór: 53 treningowe, 10 kontrolnych, 8 testowych. Powtórki: 1002 wcześniejsze przykłady. Zachowano licencję i źródła, a całe rozmowy rozdzielono między zbiory. Testy nie występują w zbiorze powtórkowym.

Wykonano 120 kroków na CPU; wybrano krok 40 według kontroli NLL. Zmieniono 83 tensory, w tym wagi generatorów obu połówek. Testowe NLL spadło z 6.2430 do 5.8440 (6.4%), lecz nie oznacza to sprawnej rozmowy.

Wariant ODRZUCONY: fakty 8/8, definicje 6/16 (wcześniej 16/16), nowe rozmowy 0/8 według ręcznej oceny spójności i zgodności z pytaniem. Siedem odpowiedzi to pozostałość „S2]”, jedna to niespójne zdanie. Niczego nie wdrożono do panelu; wcześniejsze zaakceptowane wagi są nietknięte.

Wniosek: ogólny wskaźnik błędu nie zabezpiecza konkretnej umiejętności. Kolejne próby muszą kontrolować osobno definicje i fakty na zbiorach kontrolnych oraz sprawdzać całe generowane odpowiedzi. Potrzebny jest znacznie większy sprawdzony korpus rozmów; ten mały blok nie wystarczył do przełamania wcześniejszego sposobu generowania.
'''
(O/'RESULT.md').write_text(note,encoding='utf-8')
print(json.dumps({'decision':r['deployment_decision'],'regression':r['historical_regression']}))
