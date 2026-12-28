from pathlib import Path
import json,hashlib,sys
import torch
from tokenizers import Tokenizer
W=Path(__file__).resolve().parent
sys.path.append((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
from native_generator import Generator
from prefix_role_bridge import PrefixRoleBridge
from bridge_dialogue_runtime import BridgeDialogueRuntime
torch.set_num_threads(1)
old=json.loads((W/'prefix-role-bridge-20261023-v2/report.json').read_text(encoding='utf-8'))
R=W/'prefix-role-bridge-20261023-v3-native'
new=json.loads((R/'report.json').read_text(encoding='utf-8'))
model=restore_joint(torch.load(W/'joint-rehearsal-protected-v1/candidate.pt',weights_only=True,map_location='cpu')).eval()
cp=torch.load(W/'relational-binding-20261023-v3/candidate.pt',weights_only=True,map_location='cpu')
native=Generator(**cp['config']);native.load_state_dict(cp['weights']);native.eval()
candidate=torch.load(R/'candidate.pt',weights_only=True,map_location='cpu')
config={'width':cp['config']['width'],'context_width':model.config['width'],'inner':64}
candidate.update(config=config,decoder_kind='standalone_native_generator',native_checkpoint_sha256=hashlib.sha256((W/'relational-binding-20261023-v3/candidate.pt').read_bytes()).hexdigest(),base_checkpoint_sha256=hashlib.sha256((W/'joint-rehearsal-protected-v1/candidate.pt').read_bytes()).hexdigest())
candidate.pop('output_sha256',None);candidate['width']=config['width']
torch.save(candidate,R/'candidate.pt')
bridge=PrefixRoleBridge(**config);bridge.load_state_dict(candidate['weights']);bridge.eval()
runtime=BridgeDialogueRuntime(model,native.output,bridge,generator=native,tokenizer=Tokenizer.from_str(cp['tokenizer_json']))
counts=[0,0];seen=[[],[]]
def count(i):
    def record(module,args):counts[i]+=1;seen[i].append(args[0].clone())
    return record
handles=[core.base.embedding.register_forward_pre_hook(count(i)) for i,core in enumerate(model.cores)]
row=new['results']['bridge']['outputs'][0]
answer=runtime.answer(row['prompt'],max_new_tokens=100)
for h in handles:h.remove()
assert counts==[1,1],counts
assert torch.equal(seen[0][0],seen[1][0])
assert answer['text']==row['generated'],(answer,row)
trace={'analysis_calls':counts,'identical_input_tokens':True,'output_matches_experiment':True,'first_and_second_core_input_only':True,'answer':answer,'deployed':False}
(R/'runtime-verification.json').write_text(json.dumps(trace,ensure_ascii=False,indent=2),encoding='utf-8')
lines=['# Pomost wejścia i jednego wyjścia TSI — 23.10.2026','','Dwa badania lokalne. Wagi obu analizatorów i odpowiednich generatorów pozostawały zamrożone. Uczono wyłącznie pomost. Wynik wymaga całej zgodnej odpowiedzi i zakończenia EOS; sama obecność liczby lub koloru nie wystarcza. To ocena zgodności z pełną odpowiedzią wzorcową, nie dowód, że każda inna parafraza jest błędna.','','## Dotychczasowa głowica dialogowa','','| Wariant | Nowe przykłady | Zachowane odpowiedzi |','|---|---:|---:|']
for mode,name in [('single','Jedna połówka'),('dual','Dwie połówki, dotychczasowe sprzężenie'),('bridge','Dwie na wejściu, pomost, jedno wyjście')]:
    r=old['results'][mode];lines.append(f"| {name} | {r['test_correct']}/{r['test_total']} | {r['legacy_correct']}/{r['legacy_total']} |")
lines+=['','## Nowszy generator własny TSI','','W tym badaniu wyjście stanowi osobny, wcześniej wytrenowany generator TSI. Obie połówki są analizatorami wejścia. Porównanie z poprzednią tabelą nie izoluje wpływu pomostu, ponieważ zmieniono generator; wpływ pomostu oceniamy wyłącznie wewnątrz poniższej tabeli.','','| Wariant | Odłożone przykłady | Zachowane odpowiedzi |','|---|---:|---:|']
for mode,name in [('single','Generator bez pomostu'),('bridge','Ten sam generator z pomostem dwóch analizatorów')]:
    r=new['results'][mode];lines.append(f"| {name} | {r['test_correct']}/{r['test_total']} | {r['legacy_correct']}/{r['legacy_total']} |")
lines+=['',f"Rozwój odpowiedzi na znanym zbiorze rozwojowym: {new['development_before']}/{new['development_total']} → {new['development_selected']}/{new['development_total']}.",'','## Granice i decyzja','','Pierwsza połówka nie otrzymuje wygenerowanych tokenów. W drugim badaniu także druga połówka działa wyłącznie na wejściu. Zweryfikowano na rzeczywistym modelu po jednym wywołaniu analizatora i identyczne tokeny wejściowe; odpowiedź modułu wykonawczego zgadza się z eksperymentem. Kontekst pomostu jest lokalny dla żądania. Wymiary wejścia i wyjścia dopasowuje uczona projekcja, bez sztucznego powielania wag.','','Uczenie korzystało z 84 zdań treningowych i powtórek wcześniej poprawnych odpowiedzi. Zbiór końcowy zawiera osiem przykładów i nie służył do wyboru checkpointu. To mała próba inżynierska, nie kwalifikacja swobodnej rozmowy. Dokładne dane, wszystkie odpowiedzi i protokoły zachowano w katalogach badania.','','Pomost nie został wdrożony do MUZ, walidatora ani głównego panelu. Działający wariant jednej połówki pozostaje aktywny. Żadnych wag ani danych użytkownika nie usunięto.']
if new['candidate_for_deployment']:lines+=['','Pomost spełnił kryteria małego porównania; potrzebna jest oddzielna kwalifikacja aplikacyjna przed podmianą.']
else:lines+=['','Kandydat nie spełnił kryterium poprawy na odłożonych pełnych odpowiedziach z zachowaniem kontroli pamięci. Nie ma podstaw do podmiany działającej wersji.']
path=W/'POMOST_TSI_2026-10-23.md';path.write_text('\n'.join(lines)+'\n',encoding='utf-8')
print(json.dumps({'report':str(path),'native_results':{k:{a:b for a,b in v.items() if a!='outputs'} for k,v in new['results'].items()},'runtime_analysis_calls':counts,'candidate_for_deployment':new['candidate_for_deployment'],'deployed':False},ensure_ascii=False),flush=True)
