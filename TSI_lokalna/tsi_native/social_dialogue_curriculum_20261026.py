"""Ordinary openings and topic-dependent follow-ups; training examples only."""
from unified_conversation import fresh_state,update_state
from adaptive_conversation_context import build_prompt

GREETINGS={
 'train':['Hej, porozmawiamy chwilę?','Dzień dobry. Czy możemy porozmawiać?','Cześć, mam ochotę pogadać.','Witaj. Chcę cię o coś zapytać.','Hej! Masz czas na krótką rozmowę?','Dzień dobry, potrzebuję rozmowy.','Cześć. Możemy chwilę porozmawiać?','Witaj, chciałbym chwilę pogadać.'],
 'dev':['Hej, znajdziesz moment na rozmowę?','Cześć, porozmawiasz ze mną?'],
 'held':['Witam. Czy możemy wymienić kilka zdań?','Hej, chciałbym teraz z tobą porozmawiać.']}
TOPICS=[
 ('rysowanie','rysowania','Zacznij od prostych kształtów i obserwowania przedmiotu. Nie musisz od razu rysować szczegółów.','Narysuj kubek jako owal i dwa boki. Potem dodaj ucho.'),
 ('programowanie','programowania','Programowanie polega na zapisywaniu instrukcji dla komputera. Zacznij od małego zadania.','Prosty program może wczytać dwie liczby i wyświetlić ich sumę.'),
 ('pisanie opowieści','pisania opowieści','Wybierz bohatera, jego cel i przeszkodę. Potem opisz pierwszy krok bohatera.','Bohater znajduje list i próbuje ustalić, kto go napisał.'),
 ('planowanie dnia','planowania dnia','Wybierz najważniejsze zadanie i ustal czas na odpoczynek. Plan powinien być możliwy do wykonania.','Zaplanuj jedno zadanie rano, a po nim krótką przerwę.'),
 ('czytanie','czytania','Wybierz krótki tekst, który cię interesuje. Po przeczytaniu przypomnij sobie jego główną myśl.','Przeczytaj stronę opowiadania i powiedz własnymi słowami, co się wydarzyło.')]

def build_social(tok,reader,role_tokens=False,max_tokens=300):
 out={};audit={}
 for split in ('train','dev','held'):
  rows=[];seen=set();skipped=[]
  for gi,greeting in enumerate(GREETINGS[split]):
   first='Dzień dobry. Słucham, o czym chcesz porozmawiać?' if greeting.startswith('Dzień') else 'Cześć. Chętnie porozmawiam. Co cię interesuje?'
   for ti,(topic,genitive,explanation,example) in enumerate(TOPICS):
    second=f'Interesuje mnie {topic}.' if split=='train' else f'Chcę lepiej zrozumieć {topic}.' if split=='dev' else f'Zajmijmy się tematem: {topic}.'
    third='Możesz pokazać to na przykładzie?' if split=='train' else 'Użyj jednego prostego przykładu.' if split=='dev' else 'Przedstaw konkretny sposób użycia.'
    fourth='Czego dotyczy ten przykład?' if split=='train' else 'Jaki temat wyjaśnia ten przykład?' if split=='dev' else 'Przypomnij temat naszej rozmowy.'
    turns=[(greeting,first),(second,explanation),(third,example),(fourth,f'Rozmawiamy o temacie „{topic}”. Przykład dotyczy {genitive}.')];state=fresh_state()
    for turn,(user,answer) in enumerate(turns):
     decision=reader.read(user);state=update_state(state,user,decision);goal=decision['goal'] if decision.get('accepted') else 'other';prompt,budget=build_prompt(state,user,goal,tok,max_tokens=max_tokens,role_tokens=role_tokens);current={**state,'turns':[]};query,_=build_prompt(current,user,goal,tok,max_tokens=max_tokens)
     key=prompt,query,answer
     if budget['omitted_whole_turns']:skipped.append((gi,ti,turn))
     elif key not in seen:
      rows.append(dict(prompt=prompt,decoder_prompt=query,answer=answer,user=user,history=list(state['turns']),episode=f'{split}-social-{gi}-{ti}',topic='conversation_opening' if turn==0 else 'topic_and_followup',turn=turn+1,split=split,evidence_scope=False,context_budget=budget));seen.add(key)
     state['turns'].append(dict(user=user,assistant=answer))
  out[split]=rows;audit[split]=dict(rows=len(rows),skipped=skipped)
 sets=[{(r['prompt'],r['decoder_prompt']) for r in out[s]} for s in ('train','dev','held')]
 assert not (sets[0]&sets[1] or sets[0]&sets[2] or sets[1]&sets[2])
 out['audit']=audit;return out
