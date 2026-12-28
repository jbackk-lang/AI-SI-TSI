from pathlib import Path
W=Path(__file__).parent
s=(W/'train_knowledge_intent_v5.py').read_text(encoding='utf-8').replace('knowledge-intent-v5','knowledge-intent-v6')
s=s.replace("LABELS=['knowledge','web_lookup','audit','capabilities','other']","LABELS=['knowledge','web_lookup','audit','capabilities','other','source_reference','context_summary']")
extra="""patterns['source_reference']=['skąd masz te informacje','podaj źródło tej odpowiedzi','pokaż link do źródła','skąd pochodzi ten tekst','na jakim źródle oparłeś odpowiedź','który artykuł przeczytałeś','gdzie mogę sprawdzić te informacje','podaj adres strony z której korzystasz','wskaż źródło swojej wypowiedzi','z jakiej strony to pochodzi','where did you get this information','show me the source link','what is the source of your answer','cite the source','which article did you read','provide the reference','podaj źródła','pokaż skąd to wiesz']
patterns['context_summary']=['wyjaśnij to prościej','napisz to krócej','skróć poprzednią odpowiedź','streść ten tekst','podsumuj podany materiał','wyjaśnij to prościej w dwóch zdaniach','krócej proszę','przygotuj skrót tego artykułu','streść przeczytane źródło','zrób krótkie podsumowanie','summarize this text','make it shorter','explain that more simply','shorten the previous answer','give me a brief summary','summarise the article','ujmij to zwięźle','opisz to w skrócie']
"""
s=s.replace('train=[];dev=[];test=[]',extra+'train=[];dev=[];test=[]')
(W/'train_knowledge_intent_v6.py').write_text(s,encoding='utf-8')
