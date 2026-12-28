# Trening czytnika działań — 19 października 2026

Aktywny moduł: `TSI-OPERANDS-SUBWORD-P231431-effabef7`, 231431 parametrów. Dodano uczone reprezentacje fragmentów słów i ponownie trenowano dwukierunkowy GRU z wyborem operacji i wskaźnikami argumentów. Rdzeń H512 nie został zmieniony. To trening odczytu czterech działań na dwóch liczbach, nie ogólnego generatora wypowiedzi.

Trening: 992 wiersze, 88 rodzin. Zbiór rozwojowy: 64/64. Rodziny końcowego sprawdzianu nie uczestniczyły w gradientach ani wyborze checkpointu. Surowy odczyt wszystkich wskaźników: 104/128 na wcześniejszych rodzinach i 96/104 na nowych. Po wymaganiu pewności 0,97 moduł przyjął odpowiednio 104/128 i 72/104; wszystkie przyjęte były poprawne w tym sprawdzianie. Poprzednik przyjmował odpowiednio 80 i 8. Zachowano wszystkie wcześniej przyjęte poprawne przypadki oraz 22 wcześniejsze działania i plany z dotychczasowym narzędziem rezerwowym. 17 prób negatywnych odrzucono. Integracja: 17 testów, w tym działanie modelu po wyłączeniu starego parsera pełnych poleceń.

`sumuj osiem i 7` daje 15 na podstawie wytrenowanych wag. Nie zainstalowano aliasu polecenia ani zamiany całej frazy na wzór. Niskie zaufanie nadal powoduje przekazanie do dotychczasowej ścieżki lub brak wykonania. Wynik na syntetycznych danych nie dowodzi ogólnego rozumienia języka. Trening nie odbywa się sam podczas rozmowy.

Zmiana dotyczy ogólnej TSI. Wcześniejsza paczka portable walidatora pozostaje osobną wersją. Przygotowane osobno reguły porad pisarskich i pytań o możliwości nie zostały wdrożone.
