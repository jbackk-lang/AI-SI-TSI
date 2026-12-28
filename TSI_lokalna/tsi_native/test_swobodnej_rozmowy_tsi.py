"""Zwykły Python: rozmowa z lokalnym TSI, dosłowny zapis odpowiedzi.

Uruchom panel TSI, potem ten plik. Używa nowej, osobnej rozmowy.
Nie dopisuje podpowiedzi, oczekiwanych odpowiedzi ani treningu wag.
"""
import json
import time
from collections import Counter
from pathlib import Path
from urllib.request import Request,build_opener,HTTPCookieProcessor
from urllib.error import HTTPError
from http.cookiejar import CookieJar
from urllib.parse import urlparse

ADRES='http://127.0.0.1:8791'
PYTANIA=[
    'Cześć, jak się masz?',
    'Chciałbym po prostu chwilę porozmawiać. O czym możemy?',
    'Piszę krótką historię o osobie, która wraca do rodzinnego miasta. Jak mógłbym zacząć?',
    'Ma być spokojna i trochę tajemnicza. Zaproponuj pierwsze dwa zdania.',
    'W tej historii bohater ma na imię Piotr. Spotkanie z Ewą planował na 10, ale przesunął je na 12.',
    'O której teraz ma spotkanie?',
    'A jaka godzina była wcześniej?',
    'Teraz zmienił termin jeszcze raz, na 9. Powiedz, co się zmieniło.',
    'Czyli Ewa na pewno jest jego siostrą?',
    'Nie wiemy, czy są rodzeństwem. Jak byś to zaznaczył w opowieści?',
    'Co zapamiętałeś z naszej rozmowy?',
    'Której informacji Ci brakuje, żeby kontynuować historię?',
]

def testuj(adres=ADRES,katalog=None):
    target=urlparse(adres)
    if target.scheme!='http' or target.hostname not in ('127.0.0.1','localhost'):
        raise ValueError('Podaj adres lokalnego panelu TSI.')
    client=build_opener(HTTPCookieProcessor(CookieJar()))
    def wyslij(sciezka,dane):
        request=Request(adres+sciezka,data=json.dumps(dane,ensure_ascii=False).encode('utf-8'),
            headers={'Content-Type':'application/json','Origin':adres})
        try:
            with client.open(request,timeout=120) as response:return json.load(response)
        except HTTPError as error:
            raise RuntimeError(error.read().decode('utf-8',errors='replace')) from error
    wyslij('/api/new-conversation',{})
    folder=Path(katalog) if katalog else Path(__file__).resolve().parent/'wynik_rozmowy_tsi'
    folder.mkdir(parents=True,exist_ok=True)
    rows=[]
    for number,text in enumerate(PYTANIA,1):
        start=time.perf_counter()
        result=wyslij('/api/message',dict(text=text,mode='auto',response_language='pl'))
        answer=str(result.get('answer',''))
        rows.append(dict(turn=number,user=text,tsi=answer,seconds=round(time.perf_counter()-start,3),
                         status=result.get('status'),intent=result.get('dialogue',{}).get('intent'),response=result))
        print(f'\n{number}. TY: {text}\nTSI: {answer}',flush=True)
        (folder/'rozmowa.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
        transcript='\n\n'.join(f"### {r['turn']}. Ty\n\n{r['user']}\n\n**TSI:**\n\n{r['tsi']}" for r in rows)
        (folder/'rozmowa.md').write_text('# Rzeczywista rozmowa z lokalnym TSI\n\n'+transcript+'\n',encoding='utf-8')
    counts=Counter(r['tsi'].strip() for r in rows)
    summary=dict(turns=len(rows),unsupported=sum(r['intent']=='unsupported' for r in rows),
        repeated_identical_responses=sum(n-1 for n in counts.values()),
        mean_seconds=round(sum(r['seconds'] for r in rows)/len(rows),3),
        hints=False,training=False,scripted_tsi_answers=False)
    (folder/'podsumowanie.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print('\nZapisano rozmowa.md, rozmowa.json i podsumowanie.json.',flush=True)
    return rows,summary

if __name__=='__main__':
    try:testuj()
    except (OSError,ValueError,RuntimeError) as error:print('Nie udało się przeprowadzić rozmowy:',error)
