from pathlib import Path
import json
W=Path(__file__).resolve().parent;D=W/'publish-readmes-20261023/AI-SI-TSI'
r=json.loads((W/'recurrent-memory-probe-20261024/result.json').read_text())
c=json.loads((W/'recurrent-memory-replay-control-20261024/result.json').read_text())
h=json.loads((W/'ternary-readout-20261024/result.json').read_text())
rows=json.loads((W/'recurrent-memory-probe-20261024/answers.json').read_text(encoding='utf-8'))
control=json.loads((W/'recurrent-memory-replay-control-20261024/answers.json').read_text(encoding='utf-8'))
summaries={**r['summary'],'source_replay':c['summary']['source_replay']}
lines=['# Rekurencyjna pamięć i odczyt T/F/U — 24 października 2026','',
'## Powtórki i odczyt statusów','',
'Przed nowym uczeniem wykonano rzeczywiste powtórki 59 znanych przykładów. Zachowano 59/59 odpowiedzi. Sama projekcja statusów do pamięci enkoderów nie poprawiła odpowiedzi F/U. Następnie uczono dodatkową warstwę wyjściową przy zachowanych wagach pozostałej sieci.', '',
f"Przy podawaniu prawidłowego początku odpowiedzi nowa warstwa uzyskała {h['training_before']}/{h['training_total']} → {h['training_after']}/{h['training_total']} ćwiczeń treningowych oraz {h['held_before']}/{h['held_total']} → {h['held_after']}/{h['held_total']} oddzielnych przykładów. Pełne, samodzielnie wygenerowane odpowiedzi w rozmowie: **{h['actual_exact']}/{h['actual_total']}**. To odrębne pomiary; wynik przy prawidłowym początku nie jest wynikiem swobodnej rozmowy.", '',
f"Chronione odpowiedzi: **{h['protected_exact']}/{h['protected_total']}**. Kandydat: **{h['parameters']:,} parametrów**, **{h['checkpoint_MB']:.3f} MB** pliku wag (MB dziesiętne). Sześć macierzy reguł zachowano. Model pozostaje lokalnym wariantem badawczym.", '',
'## Próba pamięci rekurencyjnej podczas generowania','',
'W historycznym TIMDR odnaleziono generator z dwiema pamięciami aktualizowanymi jako 0,5 × poprzedni stan + 0,5 × nowy stan. Oryginał używa także losowych projekcji, tanh i pętli topologicznej. W tej próbie podłączono adaptację mechanizmu podtrzymywania stanu do reprezentacji istniejących enkoderów TSI; nie jest to przeniesienie całego historycznego generatora.', '',
'Adaptacja: h1 = a·h1 + (1−a)·x; h2 = a·h2 + (1−a)·h1. Dwa stany na źródło są dodatkowymi tokenami pamięci dekodera. Sprawdzono a=0,5 oraz a=0,8. Przez cały czas generowania odczytywany jest ten sam, zamrożony stan.', '',
'Tematy i miejsca zapisu wskazuje program sprawdzający. Automatyczne rozpoznawanie tematów oraz wyszukiwanie w dużej pamięci nie były przedmiotem tego testu. Dane aktualne są nadal dostępne w zwykłym kontekście. Wagi nie były trenowane ani zmieniane.', '',
'Dziesięć przypadków: dwie osoby × pojedynczy fakt, trzykrotne powtórzenie, zmiana tematu, poprawienie faktu oraz trzykrotne powtórzenie poprawki. Oceniono całą wygenerowaną odpowiedź, włącznie z osobą, kolorem i poprawnością zapisu. Dodatkowa kontrola podaje ponownie bieżące reprezentacje źródła bez rekurencji, z taką samą liczbą tokenów.', '',
'| Wariant | Pełne poprawne odpowiedzi | Poprawione względem bazowego | Pogorszone | Średni czas generowania |',
'|---|---:|---:|---:|---:|']
labels={'baseline':'Bez dodatkowej pamięci','echo_0.5':'Rekurencja 0,5','echo_0.8':'Rekurencja 0,8','source_replay':'Ponowne źródło bez rekurencji'}
for key,s in summaries.items():
 lines.append(f"| {labels[key]} | {s['exact']}/{s['total']} | {s['improved']} | {s['worsened']} | {s['mean_seconds']:.3f} s |")
replay={v['case']:v['answer'] for v in control if v['variant']=='source_replay'}
same=sum(v['answer']==replay[v['case']] for v in rows if v['variant']=='echo_0.5')
lines+=['',f'**Wniosek:** odpowiedzi rekurencji 0,5 i zwykłego ponownego źródła były identyczne w **{same}/10** przypadków. Ta próba nie wykazała przewagi rekurencji nad dodatkowym kontekstem. Mechanizm wymaga nauczenia odczytu, zanim będzie można ocenić jego przydatność w szerszej rozmowie.']
lines+=['', 'Czasy dotyczą tylko generowania odpowiedzi, bez wcześniejszego zbudowania pamięci. Mała, sekwencyjna próba na CPU nie jest miarodajnym porównaniem szybkości.', '',
'## Rzeczywiste odpowiedzi','', '| Przypadek | Wariant | Odpowiedź |', '|---|---|---|']
for row in rows+[v for v in control if v['variant']=='source_replay']:
 lines.append(f"| {row['case']} | {labels[row['variant']]} | {row['answer'].replace('|',' / ')} |")
lines+=['', '**Swobodna rozmowa nie osiągnęła wymaganego poziomu.** Wynik dotyczy tej adaptacji i tych dziesięciu przypadków. Pamięć pozostawała stała podczas odpowiedzi; pomyłki dotyczące osób i zmiany tematu wymagają dalszego uczenia odczytu. Działających aplikacji, ich wag i portable nie podmieniono.', '']
target=D/'docs/REKURENCJA_I_ODCZYT_TFU_2026-10-24.md';target.write_text('\n'.join(lines),encoding='utf-8')
readme=D/'README.md';text=readme.read_text(encoding='utf-8')
assert '## Pamięć rekurencyjna — próba' not in text
s=r['summary'];b=s['baseline'];a=s['echo_0.5'];z=s['echo_0.8'];p=summaries['source_replay']
addition=f"## Pamięć rekurencyjna — próba\n\nPodłączono w wariancie badawczym adaptację historycznej pamięci TIMDR do generatora. Pełne odpowiedzi: **{b['exact']}/{b['total']} bez dodatku, {a['exact']}/{a['total']} przy rekurencji 0,5, {z['exact']}/{z['total']} przy 0,8**. Ponowne podanie źródła bez rekurencji: **{p['exact']}/{p['total']}**. Swobodna rozmowa **nie osiągnęła wymaganego poziomu**; działające aplikacje zachowują dotychczasowe wagi. [Wyniki i odpowiedzi](docs/REKURENCJA_I_ODCZYT_TFU_2026-10-24.md).\n\n"
text=text.replace('## Model i rozmiar',addition+'## Model i rozmiar')
text=text.replace('| Kandydat po ostatnich powtórkach | **23 542 811 parametrów**, **97,80 MB** zapisu wag; zachowany lokalnie |',f"| Najnowszy kandydat z odczytem T/F/U | **23 843 739 parametrów**, **95,874 MB** zapisu wag; zachowany lokalnie |")
text=text.replace('| Kontrola ostatniego treningu | Chronione odpowiedzi **56/56**; pytania o wcześniejsze informacje **5/12 → 7/12** |','| Kontrola ostatniego treningu | Chronione odpowiedzi **59/59**; pełne odpowiedzi nowego odczytu w rozmowie **1/6** |')
readme.write_text(text,encoding='utf-8')
history=D/'HISTORIA_TSI.md';old=history.read_text(encoding='utf-8')
history.write_text(old+'\n\n## 24 października — powtórki, odczyt T/F/U i pamięć rekurencyjna\n\nWykonano powtórki 59 znanych przykładów przed nowym treningiem. Porównano projekcję statusów do pamięci z uczoną warstwą wyjściową. Następnie podłączono eksperymentalny stan rekurencyjny do generowania i porównano go z bazową siecią oraz ponownym podaniem źródła. [Dokładne wyniki i odpowiedzi](docs/REKURENCJA_I_ODCZYT_TFU_2026-10-24.md). Działających wag nie podmieniono.\n',encoding='utf-8')
print(json.dumps(dict(report=str(target),summary=summaries),ensure_ascii=False))
