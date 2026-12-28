from human_replay import *

def main():
 torch.set_num_threads(1)
 p=json.loads((RUN/'protocol.json').read_text(encoding='utf-8'));r=json.loads((DEST/'report.json').read_text(encoding='utf-8'))
 cp=torch.load(RUN/'best.pt',weights_only=True);m=DirectRouter(cp['word_index']);m.load_state_dict(cp['weights']);m.eval()
 audited=[];influences=[]
 for i,row in enumerate(p['final']):
  label=3 if i in [2,11,14,23] else row['label']
  audited.append(dict(text=row['text'],label=label,original_label=row['label']))
 for row in r['tests']['fresh_final']['rows']:
  if row['correct']:continue
  words=m.tokenize(row['text']);texts=[' '.join(words[:i]+words[i+1:]) for i in range(len(words))]
  with torch.no_grad():
   logits=m.run(texts)[0];expected=LABELS.index(row['expected']);wrong=LABELS.index(row['predicted']);margin=logits[:,expected]-logits[:,wrong]
  order=margin.argsort(descending=True)[:4].tolist()
  influences.append(dict(text=row['text'],expected=row['expected'],predicted=row['predicted'],removals_most_improving_expected_margin=[dict(token=words[i],margin=float(margin[i])) for i in order],interpretation='Occlusion diagnostic, not a causal proof of a unique mechanism.'))
 save_json(DEST/'word_occlusion.json',influences)
 save_json(DEST/'audited_disclosed_rows.json',audited)
 (DEST/'AUDYT_ETYKIET.md').write_text('''# Audyt kontraktu językowego

Oryginalny wynik 55/60 pozostaje bez zmian w raporcie. Audyt dotyczy wszystkich 60 zdań, a nie tylko błędnych odpowiedzi modelu.

Cztery pozycje (indeksy 2, 11, 14, 23) mówią o samych „obliczeniach”, bez wskazania pierwiastków, rozwiązania równania ani innego konkretnego obliczenia. Dwa z tych zdań były pierwotnie ocenione jako solve, a dwa jako solve_plot. Przy ścisłym kontrakcie menedżer powinien w nich dopytać o rodzaj obliczenia. Dotyczy to również dwóch odpowiedzi wcześniej zaliczonych modelowi jako poprawne. Nie używamy zmiany etykiet do ogłoszenia spełnienia celu.

Ujawnione zdania z audytem mogą odtąd służyć jako DEV lub materiał treningowy, nie nowy ślepy finał. Kolejny niezależny finał ma jawnie określać rozwiązanie równania, pierwiastki lub wartości niewiadomej w klasach solve/solve_plot. Niejednoznaczne obliczenia pozostają clarify. Pozytywne żądanie samej części graficznej jest plot nawet przy zakazie nieokreślonych obliczeń.

Word_occlusion.json zawiera dodatkową diagnostykę wpływu usunięcia poszczególnych słów na pięć pierwotnie błędnych odpowiedzi. To diagnostyka czułości, nie dowód jednoznacznej przyczyny.
''',encoding='utf-8')
 print(json.dumps(dict(audited_rows=len(audited),ambiguous_indices=[2,11,14,23],original_score_preserved=True,occlusion_cases=len(influences))))

if __name__=='__main__':main()
