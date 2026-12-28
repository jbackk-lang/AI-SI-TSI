from pathlib import Path
import json
w=Path('work/tsi-native-source/full-text-v1');r=json.loads((w/'shake-probe.json').read_text(encoding='utf-8'))
s='''# Kontrolowane „otrząśnięcie” — 21 października 2026

Na kopii niewdrożonego kandydata wykonano pięć prób z szumem dodanym do wejścia rekurencyjnej pamięci H512: skale 0.01, 0.1 i 0.5 oraz trzy różne ziarna dla skali 0.1. Badano osiem przykładów rozwojowych: pytania o fakty, definicje, brakujące informacje i dialog. To mała próba diagnostyczna, nie trening ani nowy sprawdzian odłożony.

We wszystkich próbach wynik pozostał 3/8 pełnych odpowiedzi oraz 8/8 wskazań źródła. Żadna wygenerowana odpowiedź nie zmieniła się względem próby bez zaburzeń. Błąd liczbowy zmieniał się nieznacznie (1.02241–1.02376 wobec 1.02252 bez szumu), bez poprawy odpowiedzi.

Po usunięciu zaburzeń i wyczyszczeniu tymczasowych cache odpowiedzi oraz błąd powróciły dokładnie do wyniku początkowego. Wagi nie zmieniły się. Nie modyfikowano uruchomionej aplikacji, trwałych notatek ani aktywnego checkpointu. Test nie wykazał korzyści z takiego pobudzania; nie przesądza o skuteczności osobnego treningu z regularizacją szumem.
'''
(w/'SHAKE_PROBE.md').write_text(s,encoding='utf-8')
