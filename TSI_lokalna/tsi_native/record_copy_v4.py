from pathlib import Path
p=Path('work/ai-si-public-docs/docs/SOURCE_DIALOGUE_TRAINING_2026-10-21.md')
s=p.read_text(encoding='utf-8')
s+='''\n## Wynik wariantu v4\n\n300 kroków uczonej uwagi ograniczonej do materiału źródłowego, bez zmiany wag generatora. Strata rozwojowa 1.242 → 0.479. Na tych samych próbkach rozwojowych pełne odpowiedzi o fakty poprawiły się z 0/3 do 1/3; definicje 0/3, brak informacji 3/3, swobodny dialog 0/2. Poprawna odpowiedź: „Zofia ma bilet. [S2]”. Nadal wystąpiły ucięte zdania, uszkodzone słowa, powtórzenia i wybór niewłaściwego źródła. Są to wyniki małej próbki rozwojowej, nie ocena ogólnej trafności.\n\nWariant v4 również nie został wdrożony. Dalszy etap wymaga poprawy wyboru właściwego źródła i treningu dekodera, z oceną samodzielnie wygenerowanych pełnych odpowiedzi. Trening samej uwagi przy zamrożonym słabym generatorze nie wystarczył. Zbiór odłożony pozostaje poza treningiem.\n'''
p.write_text(s,encoding='utf-8')
