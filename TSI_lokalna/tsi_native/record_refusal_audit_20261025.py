from pathlib import Path
import json
W=Path(__file__).resolve().parent;R=W/'refusal-audit-20261025';D=W/'publish-readmes-20261023/AI-SI-TSI'
audit=json.loads((R/'result.json').read_text());logic=json.loads((R/'logic-connection.json').read_text());live=json.loads((R/'restored-live-check.json').read_text());topics=json.loads((R/'topic-associations.json').read_text());comparisons=json.loads((R/'checkpoint-comparison.json').read_text())
policy=dict(answer_target_training_allowed=False,automatic_checkpoint_promotion_allowed=False,
 reason='Investigate word meaning, topic binding and reasons for refusal before more answer-target training',
 required_order=['local_dictionary_and_word_senses','source_entity_and_topic_binding','requested_relation_or_property','evidence_sufficiency_T_F_U','answer_or_specific_clarification'],
 unknown_word_action='look up local dictionary first; ask user when missing or ambiguous; preserve definition provenance',
 semantic_completeness_is_not_intent_confidence=True,source_status_readout_enabled=False,weights_deleted=False)
(W/'RESEARCH_TRAINING_POLICY.json').write_text(json.dumps(policy,indent=2),encoding='utf-8')
p=W/'hybrid-memory-20261024/RESEARCH_CANDIDATE.json';manifest=json.loads(p.read_text());manifest['answer_training_on_hold']=True;manifest['factual_generation_approved']=False;manifest['audit_required']='refusal-audit-20261025';p.write_text(json.dumps(manifest,indent=2),encoding='utf-8')
lines=['# Powrót do odmowy i audyt znaczeń — 25 października 2026','',
'**Trening gotowych odpowiedzi zatrzymany. Nowy odczyt F/U w lokalnym panelu wyłączony.** Pliki i wagi zachowano; głównego rdzenia nie podmieniono.', '',
'## Co wykryto','',
'- W zdaniu „Kuba ma czerwony plecak” odczytywane są osoba, przedmiot i przymiotnik. Pytanie „Jaki kolor ma plecak Kuby?” nie otrzymuje poprawnego rozbioru ról. Powód: niepotwierdzona zgodność przypadków, liczby, rodzaju lub rekcji.',
'- Klasyfikator rozpoznaje ogólny zamiar „relacja” z prawdopodobieństwem około 99%, lecz nie dostarcza powiązania osoby, przedmiotu i szukanej właściwości. Tego wyniku nie można traktować jako dowodu zrozumienia pytania.',
'- W badawczej ścieżce nierozstrzygnięte znaczenie mogło przejść do swobodnego generatora. Brakowało obowiązkowej oceny wystarczalności rozumienia przed generowaniem.',
'- W trzech porównanych zapisach wag nie uzyskano poprawnej odmowy na pytaniach o zagubiony klucz i termin spotkania bez źródła. Wcześniejsze komunikaty odmowy były obsługiwane przez aplikację. Nie ustalono jeszcze wag, do których można bezpiecznie cofnąć cały generator.', '',
'## Logika T/F/U a znaczenie słów','',
f"Formalna tablica bramek: **{logic['formal_truth_table_correct']}/{logic['formal_truth_table_total']}**. Kodowanie czterech stanów ról: **{logic['packed_roundtrips']}/81** kombinacji bez zmiany etykiet. Ta kontrola nie potwierdza poprawnego rozumienia języka.", '',
f"Próba „NOT U”: surowy generator odpowiedział „{logic['raw']['answer']}”, a jawnie podłączony moduł logiczny „{logic['connected']['answer']}”. W badanym modelu wejściowym nie znaleziono podmodułów `logic_*`; swobodna generacja nie wywoływała interfejsu odpowiedzi logicznej. Problem połączenia pozostaje do rozwiązania.", '',
'Trzeba rozdzielać fałsz twierdzenia, sprzeczność danych i odrzucenie zapisu pamięci. W referencji konflikt danych jest oznaczany jako niespójność F, a prawda twierdzenia pozostaje U. Nie wolno przenosić litery F pomiędzy tymi znaczeniami bez określonego typu.', '',
'## Słowa i temat','',
'Lokalny słownik zawiera definicje „koloru” jako cechy przedmiotu, znaczenia karcianego i kwantowego. „Zamek” ma znaczenia budynku, mechanizmu drzwi i zapięcia. Nieznane słowo „glip” nie ma wpisu. Sam większy słownik nie zastępuje wyboru znaczenia i powiązania go z kontekstem.', '',
'Diagnostyczne porównanie lematu osoby i przedmiotu pozwoliło odróżnić temat Kuby od Ewy bez zależności od kolejności źródeł. Brak osoby, obca osoba, zaimek bez kontekstu i dwie osoby pozostawały nierozstrzygnięte. Był to sprawdzian diagnostyczny, bez wdrażania nowego wybierania tematów i bez generowania odpowiedzi.', '',
'Ustalona kolejność dalszej pracy: słowo i jego znaczenie → osoba i temat → szukana zależność lub właściwość → wystarczalność danych → odpowiedź albo konkretne pytanie wyjaśniające. Najpierw lokalny słownik; przy braku lub wieloznaczności wyjaśnienie użytkownika z zapisanym pochodzeniem. Odmowa jest poprawnym wynikiem przy nierozstrzygniętych danych.', '',
'## Zatrzymany eksperyment','',
'Ostatnia tura wspólnego treningu po 10 aktualizacjach dała 80/83 chronionych odpowiedzi. Aktualizacje cofnięto. Nie zapisano nowego kandydata i nie wdrożono tych wag. Sam spadek błędu ćwiczeń nie jest podstawą do włączania generowania faktów.', '',
'## Potwierdzony stan panelu','',
f"Na pytanie „Kiedy odbędzie się spotkanie?” bez źródła panel zwrócił: „{live['answer']}”. Nowy odczyt F/U jest wyłączony, a jego proces zakończony. Starsze dane i wagi pozostają zachowane. Portable, MUZ i walidatora nie zmieniano w tym cofnięciu.", '']
(D/'docs/AUDYT_ODMOW_I_ZNACZEN_TSI_2026-10-25.md').write_text('\n'.join(lines),encoding='utf-8')
p=D/'README.md';text=p.read_text(encoding='utf-8');start=text.index('## Podłączone lokalnie — odczyt F/U');end=text.index('## Trwała pamięć',start)
section='## Aktualna decyzja — odmowa przed zgadywaniem\n\n**Zatrzymano trening gotowych odpowiedzi i wyłączono nowy odczyt F/U w panelu.** Przywrócono wcześniejsze komunikaty o brakujących danych. Wagi i kopie zachowano. Problem dotyczy powiązania znaczeń słów, tematu i szukanej właściwości; samo rozpoznanie rodzaju pytania oraz poprawne tablice T/F/U tego nie rozwiązują.\n\nDalsza praca: odczyt słownika i znaczeń, przypisanie osoby i tematu, sprawdzenie danych oraz konkretne doprecyzowanie, gdy czegoś brakuje. Nowego treningu samych docelowych odpowiedzi nie wznowiono. [Wyniki audytu i cofnięcia](docs/AUDYT_ODMOW_I_ZNACZEN_TSI_2026-10-25.md).\n\n'
text=text[:start]+section+text[end:]
text=text.replace('Wytrenowane wagi wykorzystuje teraz ograniczony odczyt F/U w lokalnym panelu; pełnej rozmowy i portable nie podmieniono.','Wytrenowane wagi zachowano; odczyt F/U podłączony po tym treningu został następnie wyłączony podczas audytu znaczeń.')
text=text.replace('w panelu używany tylko do obsługiwanych F/U','zachowany lokalnie; nowy odczyt w panelu wyłączony')
p.write_text(text,encoding='utf-8')
p=D/'HISTORIA_TSI.md';p.write_text(p.read_text(encoding='utf-8')+'\n\n## 25 października — zatrzymanie wymuszania odpowiedzi i audyt\n\nPrzerwano wspólny trening po cofnięciu aktualizacji z wynikiem chronionym 80/83. Nowych wag nie wdrożono. Wyłączono podłączony wcześniej odczyt F/U i potwierdzono wcześniejszą odmowę w panelu. Zbadano rozbiór pytania, wybór tematu, słownik i rzeczywiste wywołanie logiki. [Ustalenia i stan](docs/AUDYT_ODMOW_I_ZNACZEN_TSI_2026-10-25.md).\n',encoding='utf-8')
print(json.dumps(dict(training_stopped=True,readout_enabled=False,checkpoint_candidates_deleted=False,policy_saved=True)))
