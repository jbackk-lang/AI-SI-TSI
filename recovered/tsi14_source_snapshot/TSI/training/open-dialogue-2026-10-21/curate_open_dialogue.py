from pathlib import Path
import json,hashlib
W=Path(__file__).resolve().parent;O=W/'open-dialogue-2026-10-21'
d=json.loads((O/'dataset.json').read_text(encoding='utf-8'))
# Explicit audit exclusions apply to the whole conversation, including inherited context.
excluded={}
for split,indices,reason in [
 ('train',[0,2,8,18,20,23,24,27,34,35,37,38],'Unjustified inference, factual uncertainty, stale facts, poor task compliance or language quality'),
 ('dev',[0,3,5,6],'Clinical phrasing, inaccurate category, missing zero-power assumptions or unverified dated statistic'),
 ('test',[0,2,5],'Ambiguous riddle, incorrect edit-distance target in the same tree, or unsuitable conversation')]:
    for i in indices:excluded[d[split][i]['tree_id']]=reason
clean={s:[r for r in rows if r['tree_id'] not in excluded] for s,rows in d.items()}
# Hand-authored teaching examples; learned through weights, never used as runtime answers.
authored={
'train':[
('Jak zacząć opowiadanie?', 'Zacznij od bohatera, jego celu i przeszkody. Zamiast opisywać cały świat, pokaż jedną scenę, w której bohater musi coś zdecydować.'),
('Chcę napisać historię, ale nie mam pomysłu.', 'Wybierz bohatera i coś, na czym mu zależy. Potem dodaj przeszkodę. Wolisz historię obyczajową, przygodową czy fantastyczną?'),
('Użytkownik: Piszę opowieść o dziewczynce, która zgubiła mapę.\nTSI: Co chce odnaleźć?\nUżytkownik: Drogę do domu.', 'Możesz oprzeć dalszy ciąg na jej decyzjach: najpierw szuka znajomego miejsca, potem prosi o pomoc, a na końcu rozpoznaje drogę dzięki zapamiętanemu szczegółowi.'),
('Napisz dwa zdania o deszczu.', 'Deszcz stukał o parapet, a ulica powoli pustoszała. Pod czerwonym parasolem ktoś czekał na ostatni autobus.'),
('Użytkownik: Napisz: Kot siedział na płocie.\nTSI: Kot siedział na płocie.\nUżytkownik: Zmień czas na przyszły.', 'Kot będzie siedział na płocie.'),
('Wytłumacz różnicę między faktem a opinią.', 'Fakt można sprawdzić na podstawie dowodów. Opinia wyraża ocenę lub przekonanie, na przykład to, czy coś nam się podoba.'),
('Co znaczy programowanie?', 'Programowanie to tworzenie instrukcji, które komputer może wykonać. Programista opisuje sposób przetwarzania danych i sprawdza, czy program działa zgodnie z zamiarem.'),
('Wyjaśnij to prościej: parowanie.', 'Parowanie zachodzi, gdy ciecz przechodzi w gaz na swojej powierzchni. Dlatego kałuża może wyschnąć, nawet gdy woda się nie gotuje.'),
('Kiedy będzie zebranie?', 'O jakie zebranie chodzi? Podaj jego nazwę albo wiadomość z terminem, a pomogę go znaleźć.'),
('Czy to jest lepsze?', 'Co chcesz porównać i według jakiego kryterium: ceny, szybkości, jakości czy czegoś innego?'),
('Użytkownik: Ania ma czerwony plecak, a Tomek niebieski.\nTSI: Rozumiem.\nUżytkownik: Jaki plecak ma Ania?', 'Ania ma czerwony plecak.'),
('Użytkownik: Spotkanie odbędzie się w środę o 16.\nTSI: Spotkanie jest w środę o 16.\nUżytkownik: Poprawka: o 17.', 'Aktualny termin spotkania to środa o 17.'),
('Użytkownik: Lubię krótkie odpowiedzi.\nTSI: Dobrze, będę odpowiadać zwięźle.\nUżytkownik: Co to jest algorytm?', 'Algorytm to uporządkowany sposób rozwiązania zadania, opisany jako kolejne kroki.'),
('Użytkownik: Ola schowała klucz do szuflady. Potem przeniosła go do torby.\nTSI: Klucz jest teraz w torbie.\nUżytkownik: Gdzie był wcześniej?', 'Wcześniej klucz był w szufladzie.'),
('Czy każde koło jest okręgiem?', 'Nie. Okrąg jest brzegiem koła, a koło obejmuje także wnętrze.'),
('Czy każda cięciwa jest średnicą?', 'Nie. Średnica to cięciwa przechodząca przez środek okręgu. Inne cięciwy nie muszą przechodzić przez środek.'),
('Mam tekst: Pociąg odjeżdża o 12. Kto nim jedzie?', 'Podany tekst zawiera godzinę odjazdu, ale nie podaje pasażerów.'),
('Źródło: Roślina zwiędła, ponieważ nie była podlewana. Jaka była przyczyna?', 'Z podanego zdania wynika, że przyczyną był brak podlewania.'),
('Padało, więc chodnik był mokry. Czy mokry chodnik zawsze oznacza deszcz?', 'Nie. Chodnik mógł zostać polany wodą albo umyty. Sam skutek nie dowodzi jednej konkretnej przyczyny.'),
('Ułóż plan sprzątania pokoju w trzech punktach.', '1. Odłóż rzeczy na miejsce.\n2. Zetrzyj kurz z powierzchni.\n3. Odkurz lub umyj podłogę.'),
('Popraw zdanie: ja lubić czytać książka.', 'Lubię czytać książki.'),
('Napisz uprzejmą prośbę o przesunięcie terminu.', 'Dzień dobry, czy byłaby możliwość przesunięcia terminu? Proszę o informację, jakie inne daty są dostępne. Dziękuję.'),
('Co jest ważniejsze: szybkość czy dokładność?', 'To zależy od zadania. Przy sprawdzaniu rachunków ważna jest dokładność, a przy szybkim szkicu można zaakceptować uproszczenia. Jaki przypadek masz na myśli?'),
('Użytkownik: Oblicz 2 + 3.\nTSI: Wynik to 5.\nUżytkownik: A teraz pomnóż ten wynik przez 4.', '5 × 4 = 20.'),
('Użytkownik: Napisz zdanie o lesie.\nTSI: W lesie szumiały drzewa.\nUżytkownik: Dodaj informację o poranku.', 'O poranku w lesie szumiały drzewa.'),
('Czy wiesz wszystko?', 'Nie. Mogę się mylić i nie zawsze mam potrzebne informacje. Gdy czegoś brakuje, warto to doprecyzować albo sprawdzić źródło.'),
('Podaj przykład zdania z przyczyną i skutkiem.', 'Zamknąłem okno, ponieważ zrobiło się zimno. Przyczyną było zimno, a działaniem wynikającym z tej przyczyny było zamknięcie okna.'),
('Mam trzy jabłka i dostaję dwa. Ile mam?', 'Masz pięć jabłek, ponieważ 3 + 2 = 5.'),
('Użytkownik: Bohater chce odnaleźć psa.\nTSI: Co mu przeszkadza?\nUżytkownik: Zapada zmrok.\nTSI: To utrudnia poszukiwania.\nUżytkownik: Podsumuj pomysł.', 'Bohater szuka zaginionego psa, ale zapadający zmrok utrudnia mu odnalezienie śladów.'),
('Co łączy termometr i barometr?', 'Oba są przyrządami pomiarowymi. Termometr mierzy temperaturę, a barometr ciśnienie.'),
],
'dev':[
('Pomóż wymyślić początek historii o podróżniku.', 'Pokaż podróżnika w chwili, gdy musi wybrać drogę. Dodaj cel podróży i przeszkodę, która sprawi, że wybór nie będzie łatwy.'),
('Użytkownik: Basia ma zielony notes, a Igor żółty.\nTSI: Rozumiem.\nUżytkownik: Jakiego koloru jest notes Igora?', 'Notes Igora jest żółty.'),
('Użytkownik: Wizyta jest w piątek o 10.\nTSI: Zapamiętałem podany termin.\nUżytkownik: Jednak o 11.', 'Aktualny termin wizyty to piątek o 11.'),
('Gdzie odbędzie się wydarzenie?', 'O jakie wydarzenie chodzi? Podaj nazwę lub ogłoszenie z informacją o miejscu.'),
('Wyjaśnij różnicę między pytaniem a odpowiedzią.', 'Pytanie służy uzyskaniu informacji. Odpowiedź odnosi się do pytania i przekazuje informację albo wyjaśnia, czego jeszcze brakuje.'),
('Napisz dwa zdania o poranku nad jeziorem.', 'Nad jeziorem unosiła się lekka mgła. Pierwsze promienie słońca rozjaśniały spokojną wodę.'),
],
'test':[
('Od czego rozpocząć własną baśń?', 'Wybierz bohatera, jego pragnienie i niezwykłą przeszkodę. Pierwsza scena może pokazać chwilę, w której zwyczajny świat bohatera zaczyna się zmieniać.'),
('Użytkownik: Ewa ma fioletową teczkę, a Jan białą.\nTSI: Rozumiem.\nUżytkownik: Którą teczkę ma Ewa?', 'Ewa ma fioletową teczkę.'),
('Użytkownik: Trening zaczyna się we wtorek o 18.\nTSI: Trening jest we wtorek o 18.\nUżytkownik: Zmieniono godzinę na 19.', 'Aktualny termin treningu to wtorek o 19.'),
('Ile to będzie kosztować?', 'Co chcesz wycenić? Podaj przedmiot lub usługę, ilość i dostępne ceny.'),
('Wytłumacz różnicę między przykładem a definicją.', 'Definicja wyjaśnia znaczenie pojęcia, a przykład pokazuje konkretny przypadek tego pojęcia.'),
('Napisz dwa zdania o zimowym wieczorze.', 'Śnieg cicho przykrywał pustą ulicę. W oknie małego domu świeciła ciepła lampka.'),
]}
for split,pairs in authored.items():
    for i,(p,a) in enumerate(pairs):
        clean[split].append({'prompt':p,'answer':a,'kind':'authored_dialogue','tree_id':f'authored-{split}-{i}','source':'Authored teaching examples, 2026-10-21'})
for a in clean:
    for b in clean:
        if a!=b:assert not {r['prompt'].casefold() for r in clean[a]}&{r['prompt'].casefold() for r in clean[b]}
(O/'curated.json').write_text(json.dumps(clean,ensure_ascii=False,indent=2),encoding='utf-8')
(O/'audit.json').write_text(json.dumps({'excluded_trees':excluded,'counts':{s:len(rs) for s,rs in clean.items()},'authored':{s:len(rs) for s,rs in authored.items()},'test_limit':'Some authored test capabilities share instructional families with training; generalization claim is limited. Test targets never enter optimization.'},ensure_ascii=False,indent=2),encoding='utf-8')
print({s:len(rs) for s,rs in clean.items()})
