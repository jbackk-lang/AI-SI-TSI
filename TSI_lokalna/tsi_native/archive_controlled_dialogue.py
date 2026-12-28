from pathlib import Path
import shutil,json
W=Path(__file__).resolve().parent;S=W/'open-dialogue-2026-10-21';R=S/'controlled-readout-v2'
report=json.loads((R/'report.json').read_text(encoding='utf-8'))
assert report['core_weights_unchanged']
D=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/training/controlled-dialogue-2026-10-22')))
if D.exists():raise RuntimeError('Preserve archive')
D.mkdir(parents=True)
for name in ('dialogue_readout.py','learning_controller.py','train_dialogue_readout.py','train_controlled_dialogue.py'):
    shutil.copy2(W/name,D/name)
for name in ('curated.json','audit.json','SOURCE_LICENSE','SOURCE_README.md'):
    shutil.copy2(S/name,D/name)
shutil.copytree(R,D/'controlled-readout-v2')
shutil.copytree(S/'causal-readout-v1',D/'causal-readout-v1')
note='''# Sterowane uczenie wypowiedzi — 22.10.2026

Do wspólnej reprezentacji dwóch zachowanych rdzeni dołączono uczoną warstwę wypowiedzi: dwa bloki przyczynowego transformera i odczyt słownika (1 285 376 parametrów). Rdzenie oraz dotychczasowy tor pracy ze źródłami nie zostały zmienione.

Sterownik uczy w krótkich seriach i ocenia wygenerowane odpowiedzi na przykładach uczących. Decyzja nie opiera się na NLL. Pogorszenie powoduje przywrócenie wag i stanu Adam oraz zmniejszenie tempa nauki. Ochrona pojedynczej odpowiedzi ogranicza ukrywanie regresji w średniej.

Po dwóch seriach uzyskano cztery pełne poprawne odpowiedzi na czterech ćwiczonych przykładach: doprecyzowanie zebrania, doprecyzowanie porównania, odczyt koloru plecaka i aktualizacja godziny po poprawce. To zapamiętanie/przyswojenie przykładów uczących, nie dowód generalizacji na dowolne rozmowy. Nie zmieniono modelu aktywnego w panelu. Raport zawiera pełne odpowiedzi przed i po, historię decyzji i potwierdzenie niezmienionych wag rdzenia.

Zewnętrzne rozmowy OpenAssistant: warunki w SOURCE_LICENSE. Autorskie przykłady uczące są oznaczone w curated.json. Ten katalog jest lokalnym zapisem treningu; nie opublikowano kodu ani wag.
'''
(D/'README.md').write_text(note,encoding='utf-8')
print(json.dumps({'archive':str(D),'accepted_windows':sum(r['accepted'] for r in report['history']),'rolled_back_windows':sum(not r['accepted'] for r in report['history']),'initial_score':report['initial_score'],'final_score':report['final_score'],'core_unchanged':report['core_weights_unchanged'],'panel_changed':False}))
