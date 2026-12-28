"""Actual free-form responses of the selected new core, with no rule substitution."""
import hashlib,json,time
from pathlib import Path
import torch
from tsi_clean_core import CleanTSI

torch.set_num_threads(2)
w=Path(__file__).resolve().parent
active=json.loads((w/'TSI_CLEAN_ACTIVE.json').read_text(encoding='utf-8'))
p=w/active['checkpoint'];sha=hashlib.sha256(p.read_bytes()).hexdigest();assert sha==active['sha256']
ck=torch.load(p,map_location='cpu',weights_only=True)
m=CleanTSI(**ck['config']);m.load_state_dict(ck['weights']);m.eval()
cases=[
 ('powitanie','Cześć! Jak się masz?'),
 ('mozliwosci','Co potrafisz i w czym możesz mi pomóc?'),
 ('doprecyzowanie','Oblicz kąt trójkąta.'),
 ('wyjasnienie','Dlaczego suma kątów trójkąta wynosi 180 stopni?'),
 ('pisanie','Chcę napisać opowieść. Od czego zacząć?'),
 ('brak_danych','O której zaczyna się moje spotkanie?'),
 ('kontekst','Użytkownik: Spotkanie jest o 14:30.\nTSI: Rozumiem.\nUżytkownik: Przesuń je o godzinę. Która to będzie?\nTSI:'),
 ('zmiana_tematu','Użytkownik: Porozmawiajmy o trójkątach.\nTSI: Dobrze.\nUżytkownik: Teraz zmieńmy temat. Jak zacząć oszczędzać?\nTSI:')]
outputs=[]
for name,text in cases:
    begin=time.monotonic();reply=m.generate_raw(text,max_tokens=80)
    item=dict(case=name,input=text,answer=reply['text'],termination=reply['termination'],
        seconds=round(time.monotonic()-begin,3),collapsed_to_truth_symbol=reply['text'].strip() in ('T','F','U'))
    outputs.append(item);print(json.dumps(item,ensure_ascii=False),flush=True)
report=dict(checkpoint=active['checkpoint'],sha256=sha,raw_neural_answers=True,
    rule_substitution=False,training_performed=False,outputs=outputs,
    collapsed_replies=sum(r['collapsed_to_truth_symbol'] for r in outputs),total=len(outputs))
(w/'SPRAWDZIAN_ROZMOWY_NOWEGO_RDZENIA_20261027.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
