# Delikatne sprzężenie połówek

Po treningu drugiej połowy sprawdzono domieszkę stanu pierwszej do stanu
drugiej, na odpowiadających sobie pozycjach tokenów:

`h_wyjściowe = (1 - alfa) * h_drugiej + alfa * h_pierwszej`.

Stan sprzężony zasila zarówno dekoder tokenów, jak i wybór oraz kopiowanie
źródła. Obie połowy dostają ten sam kontekst, bez dostępu do przyszłych
tokenów. Pierwsza dostarcza sygnał drugiej; nie jest to sprzężenie wzajemne,
wspólny zegar, rezonans ani dowód konsolidacji wag.

Sprawdzono alfa 0, 0,02, 0,05 i 0,10. Dobór wyłącznie na stracie
walidacyjnej z kontrolą straty dawnych zadań wskazał 0,10. Strata
walidacyjna spadła z 0,846498 do 0,824581, ale strata dawnych zadań
wzrosła z 1,312309 do 1,339280.

Pełne odpowiedzi: 1/8 przed i 1/8 po sprzężeniu; dawne zadania 5/7 przed
i po. Nie wykazano poprawy jakości odpowiedzi dzięki sprzężeniu.
Wszystkie wagi pozostały niezmienione. W tej próbie nie uczono jeszcze
przepływu pomiędzy połówkami; była to diagnostyka aktywacji podczas
wnioskowania. Wyjście wymuszono na drugiej połowie na czas pomiaru.

Pełny raport: report.json. Skrypt odtwarzający: test_core_synchronization.py.
Nic nie wdrożono do działającego panelu i nie opublikowano kodu ani wag.
