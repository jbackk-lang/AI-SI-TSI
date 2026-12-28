import sys,json,torch
from pathlib import Path
ROOT=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));sys.path.insert(0,str(ROOT))
from conversation_encoder import IntentModel,features
from torch import nn
W=Path(__file__).parent;folder=W/'knowledge-intent-v4';cp=torch.load(folder/'model.pt',weights_only=True,map_location='cpu');torch.set_num_threads(2)
m=IntentModel();m.head[-1]=nn.Linear(64,len(cp['labels']));m.load_state_dict(cp['weights']);m.eval()
cases=[('Czym jest monarchia?','knowledge'),('Co oznacza suwerenność?','knowledge'),('Opowiedz o Portugalii','knowledge'),('Jakie znasz kontynenty?','knowledge'),('What is photosynthesis?','knowledge'),('Tell me about Japan','knowledge'),('Wyszukaj w Wikipedii informację o wulkanach','web_lookup'),('Sprawdź w Wiki, co to jest republika','web_lookup'),('Przeczytaj hasło w Wikipedii - demokracja','web_lookup'),('search the web for gravity','web_lookup'),('read Wikipedia about oceans','web_lookup'),('co to jest klimat, sprawdź w Wikipedii','web_lookup'),('Sprawdź swoją ostatnią odpowiedź','audit'),('Czy twoja poprzednia odpowiedź była prawidłowa?','audit'),('Verify your last response','audit'),('Co możesz zrobić?','capabilities'),('What are your capabilities?','capabilities'),('Jakie masz możliwości?','capabilities'),('Kiedy jest spotkanie?','other'),('Komu Jan daje mapę?','other'),('Przeczytaj: Jan daje mapę Oli.','other'),('Policz 5+9','other'),('Sprawdź równanie x+1=8','other'),('cofnij','other')]
with torch.inference_mode():p=m(torch.stack([features(t.strip().strip(chr(63)+chr(33)+chr(46))) for t,_ in cases])).softmax(-1)
rows=[{'text':text,'expected':label,'predicted':cp['labels'][int(prob.argmax())],'confidence':float(prob.max()),'accepted':float(prob.max())>=.9} for (text,label),prob in zip(cases,p)]
(folder/'fresh-paraphrases.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(rows,ensure_ascii=False));print('correct',sum(r['expected']==r['predicted'] for r in rows),'of',len(rows))
