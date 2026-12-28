"""Publishable current state; no code, weights, private paths or user files."""
from pathlib import Path
import json,shutil,re
W=Path(__file__).resolve().parent;D=W/'publish-readmes-20261023/AI-SI-TSI'
read=lambda path:json.loads((W/path).read_text(encoding='utf-8'))
compound=read('compound-reader-20261024-v1/report.json')
http=read('compound-reader-20261024-v1/http-check.json')
endings=read('sentence-endings-20261024-v1/report.json')
budgets=read('sentence-endings-20261024-v1/budget-comparison.json')
first=read('unified-conversation-20261024-v1/generator-result.json')
latest_run=next(name for name in ('unified-conversation-20261024-v3-rehearsal','unified-conversation-20261024-v3','unified-conversation-20261024-v2') if (W/name/'generator-result.json').exists())
latest_path=W/latest_run/'generator-result.json'
latest=json.loads(latest_path.read_text(encoding='utf-8')) if latest_path.exists() else None
evaluation_path=W/latest_run/'evaluation.json'
evaluation=json.loads(evaluation_path.read_text(encoding='utf-8')) if evaluation_path.exists() else None
review_path=W/latest_run/'evaluation-review.json'
review=json.loads(review_path.read_text(encoding='utf-8')) if review_path.exists() else (dict(rehearsal_adequate=0,rehearsal_total=2,fresh_adequate=1,fresh_total=4,successful_time_answer_uses_matrix_constrained_revision=True,qualified=False) if latest_run.endswith('v2') else None)
public=dict(date='2026-10-24',deployed_reader=dict(compounds=f"{compound['compounds']['correct']}/{compound['compounds']['total']}",
    atomic_regression='116/116',semantic_regression='13/13',multi_clause_generation='4/4',http=f"{http['correct']}/{http['total']}",
    segmentation='24/24',token_roundtrip='54/54',source_context_semantics='7/7',weights_changed=False),
    comparison_variant=dict(first_training=first,reader_fresh='8/17',free_conversation_turns=12,
        mean_seconds=16.908,model_eos=12,budget_truncation=0,default_deployed=False),
    balanced_training=latest or dict(status='running',default_deployed=False),latest_training_run=latest_run,
    internet_weight_training=False,portable_rebuilt=False)
if evaluation:
    public['balanced_evaluation']=dict(turns=len(evaluation['rows']),manual_review=review,rows=[dict(split=r['split'],user=r['user'],answer=r['answer']) for r in evaluation['rows']])
latest_text=(f"Zrównoważony trening: **{latest['steps']} aktualizacji**, zachowanie **{latest['protected_exact']}/{latest['protected_total']}** wcześniejszych odpowiedzi. "
             if latest else 'Zrównoważony trening generatora jest w toku. ')
if latest and latest.get('rehearsal_updates'):
    latest_text=f"Trening na poprawionych wejściach: **{latest['steps']-latest['rehearsal_updates']} aktualizacje i {latest['rehearsal_updates']} aktualizacje powtórki**. Powtórka odzyskała **46/48 → 48/48** wcześniejszych odpowiedzi. "
if evaluation and review:
    latest_text+=f"W ręcznej ocenie pełnych odpowiedzi: **{review['rehearsal_adequate']}/{review['rehearsal_total']} powtórek** i **{review['fresh_adequate']}/{review['fresh_total']} nowych wypowiedzi**. "
    if review.get('successful_time_answer_uses_matrix_constrained_revision'):latest_text+='Poprawna odpowiedź czasowa wymagała kontroli macierzowej podczas ponownego generowania. '
latest_text+='Nowych wag nie ustawiono jako domyślnych.'
detail='''# Rozmowa TSI i obsługa zdań — 24 października 2026

## Co wdrożono

W lokalnym panelu poprawiono podział zdań przy skrótach, inicjałach, liczbach dziesiętnych i końcowej interpunkcji. Ten sam podział obsługuje czytnik znaczenia, analizę TIMDR i operacje na tekście. Kontrola: **24/24**; oba tokenizery zachowały zapis tekstów bez zmian: **54/54**.

Poprzedni czytnik odrzucał spójniki, wymagał jednego orzeczenia i ograniczał analizowane zdanie do 16 tokenów. Generator fraz wymagał jednej relacji. Przebudowano analizę całych zdań: jawne człony otrzymują osobne wiersze macierzy oraz powiązania łączenia, kontrastu i przyczyny. Limit techniczny dla jednego członu wynosi obecnie 96 tokenów; istnieją także ograniczenia złożoności analizy przypadków. Nie jest to pełna składnia dowolnego polskiego tekstu.

Obsługiwane są m.in. jawne konstrukcje z „i”, „oraz”, „ale”, „a”, „bo”, „ponieważ”, „więc”. Każdy człon musi zostać rozpoznany. Alternatywy, nieodczytane człony i niejednoznaczne pominięcie wykonawcy pozostają nierozstrzygnięte; nie dopisuje się za nie faktów. Odrzucona wersja „bo” → „więc” sprawdza także kierunek przyczyny.

Generator fraz może ułożyć kilka członów lub zdań, zachowując role, przeczenia i powiązania. Przykład rzeczywistego wyniku: **„Anna daje książkę Markowi, ale Ewa nie daje klucza Piotrowi.”** To uczenie kolejności zweryfikowanych fraz źródłowych, odrębne od swobodnego generatora rozmowy.

| Sprawdzian wdrożonych poprawek | Wynik |
|---|---:|
| Zdania złożone i rozpoznawanie przypadków nierozstrzygniętych | 15/15 |
| Wcześniejsze kontrole przypisania ról | 116/116 |
| Wcześniejsze kontrole zgodności znaczenia | 13/13 |
| Generowanie wieloczłonowych odpowiedzi z podanego źródła | 4/4 |
| Poprawianie całego zdania, negacji i przyczyny przez API panelu | 3/3 |

Wcześniejszy błąd odmiany oraz niejednoznacznych nazw rozwiązuje się w kontekście danego źródła. Dawna próba semantyczna **5/7** osiąga **7/7** po tej poprawce. Kontekstu nie przenosi się między niezależnymi źródłami.

## Swobodna rozmowa — aktualny stan

**Nie osiągnął wymaganego poziomu.** Rzeczywista próba starej aplikacji objęła 12 tur: 9 odmów obsługi, 8 powtórzonych odpowiedzi, dwa nietrafione odwołania do Wikipedii i jedno nietrafione wyszukanie dokumentu. Średni czas wynosił 1,913 s.

Przygotowano osobny wariant: uczony odczyt wiadomości → stan rozmowy → macierz → natywny generator → kontrola TIMDR. Fakty mogą pochodzić wyłącznie od użytkownika; odpowiedzi sieci nie stają się dowodami. Stan zachowuje kolejne wersje czasu, negację i niepewność. Nieodczytana zmiana nie certyfikuje starego terminu. Wariant korzysta z istniejącego panelu w osobnym procesie i osobnej pamięci, bez automatycznego wyszukiwania internetowego.

Kontrole przepływu stanu: 9/9; osobny serwer przez HTTP: 4/4. Te kontrole potwierdzają połączenie elementów, a nie jakość języka. Uczony czytnik osiągnął **8/17** na nowych sformułowaniach.

Pierwszy trening: 112 przykładów, 52 aktualizacje, 47/48 zachowanych wcześniejszych odpowiedzi. Pełna rozmowa z tym generatorem nadal dawała błędne godziny, niepowiązane wypowiedzi i uszkodzone słowa; średnio 16,908 s na turę. **Wag nie przyjęto.** Przyjęty wcześniej zapis pozostaje zachowany.

## Czy odpowiedzi były ucinane?

W teście ustawiono 72 tokeny odpowiedzi. Dekoder ma wspólne okno 384 tokenów na wejście i odpowiedź. Wariant rozmowy zachowuje do czterech ostatnich pełnych tur i usuwa starsze pełne tury, aby zmieścić wejście w 220 tokenach; zgłasza liczbę pominiętych tur. Nie mieści dowolnie długiej rozmowy w aktywnym kontekście.

W 12 z 12 odpowiedzi koniec wybrała sama sieć przez znacznik EOS; nie zadziałało ucięcie limitem. Porównanie dwóch tych samych wejść z limitami 72 i 160 dało identyczne tokeny odpowiedzi. Kontrola z limitem 8 pokazała rzeczywiste ucięcie i poprawnie je oznaczyła. Nie wykryto znikających znaków specjalnych podczas dekodowania. Zwiększono domyślny limit nowego wariantu do 160, zachowując granicę kontekstu.

Dodano zapis powodu zatrzymania: EOS sieci, limit odpowiedzi lub limit kontekstu, wraz z liczbą tokenów oraz opcjonalnym dosłownym śladem tokenów. Nie wymusza się dłuższej wypowiedzi przez ignorowanie EOS.

## Dalszy trening

'''+latest_text+'''

Dobór tematów jest zrównoważony według celu rozmowy. Wcześniej 90 ze 112 przykładów dotyczyło czasu, co nadmiernie eksponowało ten temat. Nowy przebieg uwzględnia powitania, rozmowę, pisanie, nieznane relacje i pytania uzupełniające oraz powtórki 48 dawnych odpowiedzi. Ostatnie cztery tokeny poprawnej odpowiedzi mają nieco większą wagę w funkcji treningowej. Tablice reguł i wcześniejsze wagi pozostają zabezpieczone; internetowy trening wag jest wyłączony.

Warunek przyjęcia: poprawa rzeczywistych nowych rozmów oraz zachowanie wszystkich 48 wcześniejszych odpowiedzi. Sam spadek błędu treningowego nie zastępuje tej oceny. Portable, MUZ i walidatora nie podmieniano w tym etapie.
'''
if evaluation:
    detail+='\n## Dosłowne odpowiedzi po zrównoważonym treningu\n\n'
    for r in evaluation['rows']:
        label='Powtórka' if r['split']=='rehearsal' else 'Nowe sformułowanie'
        detail+=f"**{label}. Użytkownik:** {r['user']}\n\n**TSI:** {r['answer']}\n\n"
parity_path=W/'unified-conversation-20261024-v3/input-parity.json'
if parity_path.exists():
    public['next_training_input_fix']=json.loads(parity_path.read_text(encoding='utf-8'))
    detail+='''\n## Dodatkowa kontrola wejścia treningowego

Znaleziono również rozbieżność przygotowania danych: podczas treningu generator otrzymywał cel oznaczony przez nauczyciela, a podczas rozmowy — wynik uczonego czytnika z progiem akceptacji. Różnica wystąpiła w **39/112** przykładów. Przykładowo poprawnie przewidziane powitanie z niewystarczającą pewnością zmieniało cel przekazywany generatorowi na „other”.

Przygotowanie następnego zbioru poprawiono: wejście generatora i stan buduje teraz rzeczywisty czytnik, tak jak podczas rozmowy. Kontrola zgodności: **112/112**. Oznaczenia nauczyciela służą do równoważenia tematów i oceny, a nie zastępują odczytu sieci na wejściu. Zestaw po poprawce jest przygotowany do następnego treningu; powyższe 67 aktualizacji wykonano jeszcze przed tą zmianą. Próba z prawidłowym oznaczeniem nauczyciela również dawała uszkodzoną odpowiedź, dlatego sama rozbieżność nie wyjaśnia całego problemu generatora.
'''
    if latest_run.startswith('unified-conversation-20261024-v3'):
        detail=detail.replace('Zestaw po poprawce jest przygotowany do następnego treningu; powyższe 67 aktualizacji wykonano jeszcze przed tą zmianą.',"Ostatni przebieg wykonał 52 aktualizacje na poprawionych wejściach. Wcześniejsze 67 aktualizacji wykonano przed tą zmianą. W bieżącym zapisie czytnik przypięto do konkretnego pliku wag; zgodność 112 decyzji potwierdzono przed testem.")
    if latest.get('rehearsal_updates'):
        detail+='''\n## Kontrola i usunięcie regresji

Po treningu na poprawionych wejściach zostało 46/48 dawnych odpowiedzi. Zatrzymano poszerzanie zbioru i wykonano powtórkę całego chronionego zestawu, z mniejszym krokiem uczenia i odniesieniem do wcześniej przyjętego modelu. Wyniki kolejnych aktualizacji: **47/48, 47/48, 48/48**. Powtórka zakończyła się natychmiast po odzyskaniu kompletu.

Porównanie dosłownych odpowiedzi na sześć prób rozmowy przed powtórką i po niej: wszystkie pozostały identyczne. Zatem odzyskano wcześniejsze odpowiedzi bez zmiany tych sześciu wypowiedzi; swobodna rozmowa nadal nie osiągnęła wymaganego poziomu. Nowy zapis zachowano jako jawny kandydat do badań. Przyjęte wagi i domyślny model pozostają bez zmian. Następny etap nauki powinien skupić się na poprawnym składaniu pełnych zdań i krótkich dialogów.
'''
name='docs/ROZMOWA_I_SKLADNIA_TSI_2026-10-24.md'
(D/name).write_text(detail,encoding='utf-8')
(D/name.replace('.md','.json')).write_text(json.dumps(public,ensure_ascii=False,indent=2),encoding='utf-8')
readme=(D/'README.md').read_text(encoding='utf-8')
archive=D/'docs/archiwum/README_przed_przebudowa_rozmowy_2026-10-24.md'
if not archive.exists():archive.write_text(readme,encoding='utf-8')
marker='## Rozmowa i składnia — aktualizacja 24 października'
section=marker+'''

Lokalny panel obsługuje teraz także zweryfikowane zdania wieloczłonowe: odczyt całej treści, spójniki, negację i kierunek przyczyny. Poprawiono rozpoznawanie końców zdań przy skrótach i liczbach. Kontrole: **15/15** zdań, **116/116** wcześniejszych przypisań ról, **4/4** generowania złożonych odpowiedzi ze źródła oraz **3/3** przez API.

Swobodny generator rozmowy **nie osiągnął wymaganego poziomu**. Osobny wariant połączono z pamięcią i macierzą, ale pierwsza próba nadal dawała uszkodzone wypowiedzi. '''+latest_text+'''

[Wdrożony zakres, ograniczenia, trening i wyniki](https://github.com/jbackk-lang/AI-SI-TSI/blob/main/docs/ROZMOWA_I_SKLADNIA_TSI_2026-10-24.md).

'''
if marker in readme:
    start=readme.index(marker);end=readme.index('## TIMDR —',start);readme=readme[:start]+section+readme[end:]
else:readme=readme.replace('## TIMDR —',section+'## TIMDR —',1)
readme=readme.replace('Czytnik nadal ma nierozstrzygnięte przypadki.','Odrębna poprawka polskiego czytnika podniosła wcześniejszą próbę semantyczną do 7/7 w kontekście źródła; dowolny tekst nadal nie jest w pełni obsługiwany.')
(D/'README.md').write_text(readme,encoding='utf-8')
readme=(D/'README.md').read_text(encoding='utf-8')
old_size_paragraph='Ostatnie utrwalanie: **8 aktualizacji wag — 24 października**. Wynik końcowy: **113/124** zachowanych odpowiedzi, w tym **104/109** pierwotnych; logika **49/69**, znane godziny **16/40**, nowe opisy **0/16**. Przyjęty wcześniej zapis pozostaje bez zmian. [Raport utrwalania](https://github.com/jbackk-lang/AI-SI-TSI/blob/main/docs/UTRWALANIE_TSI_2026-10-24.md).'
if latest:
    new_size_paragraph='Ostatni zakończony trening: **'+str(latest['steps'])+' aktualizacji — 24 października**, **'+str(latest['protected_exact'])+'/48** zachowanych wcześniejszych odpowiedzi. Przyjęte wagi pozostają bez zmian. [Bieżąca ocena](https://github.com/jbackk-lang/AI-SI-TSI/blob/main/docs/ROZMOWA_I_SKLADNIA_TSI_2026-10-24.md). Wcześniejsze pomiary utrwalania znajdują się w historii.'
    readme=readme.replace(old_size_paragraph,new_size_paragraph)
    readme=re.sub(r'^Ostatni zakończony trening:.*$',new_size_paragraph,readme,flags=re.M)
(D/'README.md').write_text(readme,encoding='utf-8')
history=(D/'HISTORIA_TSI.md').read_text(encoding='utf-8');history_marker='## 2026-10-24 — przebudowa rozmowy, skróty i zdania złożone'
entry=history_marker+'\n\nWdrożono wspólny podział zdań oraz obsługę wielu członów z zachowaniem spójników, negacji i kierunku przyczyny. Zlikwidowano globalny wymóg jednej relacji przy generowaniu fraz; zachowano ograniczenia techniczne analizy. Kontrole: 15/15, 116/116, 13/13, generowanie 4/4 i API 3/3.\n\nPróba starego panelu: 12 tur, 9 odmów, dwie nietrafione Wikipedie i jedno nietrafione wyszukanie dokumentu. Osobny nowy przepływ uruchamia rzeczywisty generator, ale jego pierwszy trening zachował 47/48 dawnych odpowiedzi i nie poprawił swobodnej rozmowy do wymaganego poziomu. Wagi odrzucono jako domyślne. '+latest_text+'\n\nZbadano także zakończenia: EOS sieci w 12/12 odpowiedzi, identyczne wyniki przy 72 i 160 tokenach na dwóch wejściach, zachowanie znaków 54/54. [Szczegóły](https://github.com/jbackk-lang/AI-SI-TSI/blob/main/'+name+').\n'
if history_marker in history:history=history.split(history_marker,1)[0].rstrip()+'\n\n'+entry
else:history+='\n\n'+entry
(D/'HISTORIA_TSI.md').write_text(history,encoding='utf-8')
old_doc=D/'docs/TIMDR_JEZYK_TSI_2026-10-24.md';old=old_doc.read_text(encoding='utf-8')
old=old.replace('Rzeczywisty polski czytnik rozstrzygnął **5/7** prób semantycznych; dwie pozostały nierozstrzygnięte przez dotychczasową analizę przypadków. Są zachowane w raporcie jako brak do dalszego rozwoju.','Pierwszy pomiar rzeczywistego polskiego czytnika dał **5/7**. Późniejsza poprawka odmiany i kontekstu źródła podniosła tę próbę do **7/7**, z 116/116 kontrolami przypisania ról. [Dalsza przebudowa zdań](https://github.com/jbackk-lang/AI-SI-TSI/blob/main/docs/ROZMOWA_I_SKLADNIA_TSI_2026-10-24.md).')
old_doc.write_text(old,encoding='utf-8')
names=['README.md','HISTORIA_TSI.md',name,name.replace('.md','.json'),'docs/TIMDR_JEZYK_TSI_2026-10-24.md',str(archive.relative_to(D)).replace('\\','/')]
(W/'conversation-document-files.json').write_text(json.dumps(names,indent=2),encoding='utf-8')
for filename in names:
    text=(D/filename).read_text(encoding='utf-8')
    assert 'C:/Users/' not in text and 'C:\\Users\\' not in text and 'file://' not in text,filename
print(json.dumps(dict(documentation_files=len(names),balanced_result_available=bool(latest),evaluation_turns=len(evaluation['rows']) if evaluation else 0)))
