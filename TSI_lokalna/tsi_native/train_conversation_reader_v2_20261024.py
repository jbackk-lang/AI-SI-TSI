"""Broader teaching after v1 diagnosis; old held examples are now rehearsal."""
from pathlib import Path
import json,random,time,torch
from torch.nn import functional as F
from conversation_frame_reader import FrameModel,features,GOALS,TAGS,LIMIT,ConversationFrameReader,tokens
from unified_dialogue_curriculum import reader_data,row
W=Path(__file__).resolve().parent;R=W/'unified-conversation-reader-20261024-v2';R.mkdir(exist_ok=True)
assert not (R/'reader.pt').exists()
torch.set_num_threads(1);torch.manual_seed(241052);rng=random.Random(241052)
base=reader_data();train=base['train']+base['held_out']
banks={
'greeting':['Hej, witam cię.','Cześć, co słychać?','Dzień dobry, jak ci idzie?','Hej, jesteś?','Cześć, możemy chwilę porozmawiać?','Witaj ponownie.'],
'chat':['Porozmawiajmy spokojnie.','Chciałbym z tobą porozmawiać.','Nie mam zadania, chcę pogadać.','O czym chciałbyś porozmawiać?','Co możemy omówić?','Mam ochotę na zwykłą rozmowę.'],
'writing':['Napisz krótką historię.','Jak zacząć opowieść?','Pomóż rozpocząć historię.','Proponuję napisać spokojną opowieść.','Podaj pierwsze zdania historii.','Zaproponuj początek opowiadania o domu.'],
'ask_now':['Jaka jest obecna godzina?','Co obowiązuje teraz?','Jaki jest bieżący termin?','Na którą godzinę ustalono spotkanie?','O której ma odbyć się spotkanie?','Podaj godzinę po zmianie planu.','Który termin zastąpił poprzedni?'],
'ask_before':['Jaki był wcześniejszy termin?','Co obowiązywało dawniej?','Podaj poprzedni plan.','Która godzina została zastąpiona?','O której spotkanie miało być pierwotnie?','Jaka była godzina przed ostatnią zmianą?'],
'recall':['Przypomnij mi nasze ustalenia.','Podsumuj przebieg rozmowy.','Jakie dane pamiętasz?','Co już wiesz z naszej rozmowy?','Przywołaj informacje z rozmowy.','Jakie fakty podałem?'],
'relation':['Czy są rodziną?','Czy to jej brat?','Nie znamy ich pokrewieństwa.','Czy wiemy, kim są dla siebie?','Czy można uznać ich za rodzeństwo?','Czy ona jest jego krewną?'],
'no_change':['Nie ustalaj nowego terminu.','Nie przesuwaj niczego.','Zachowaj godzinę.','Nie aktualizuj ustaleń.','Obecna godzina ma zostać.','Pozostańmy przy terminie.'],
'reset':['Porzućmy ten temat.','Zacznijmy nowy wątek.','Wyzeruj stan rozmowy.','Rozpocznij nową rozmowę.','Zapomnij bieżący kontekst.'],
'web':['Szukaj danych w sieci.','Poszukaj źródeł internetowych.','Wyszukaj hasło w Wikipedii.','Znajdź informacje online.','Sprawdź źródła w internecie.'],
'tool':['Oblicz równanie.','Policz wyrażenie.','Wyznacz pochodną.','Rozwiąż zadanie matematyczne.','Przelicz liczby.'],
'other':['Nie zrozumiałem.','Dziękuję.','To mi wystarczy.','Potrzebuję wyjaśnienia.','Podaj więcej szczegółów.','Wskaż, co masz na myśli.']}
prefixes=['','Proszę, ','Powiedz mi: ','Mam prośbę: ']
for goal,texts in banks.items():
    for text in texts:
        for prefix in prefixes:train.append(row(prefix+text,goal))
for a,b in [(2,4),(4,6),(6,8),(8,10),(10,12),(12,14),(14,16),(16,18),(18,20),(20,22)]:
    for template in ['Spotkanie ma być o {b}.','Od teraz obowiązuje godzina {b}.','Ustalam termin na {b}.','Przenieś spotkanie na {b}.','Zmień godzinę na {b}.','Umówmy się na {b}.','Nowa godzina to {b}.']:
        for prefix in prefixes[:2]:train.append(row(prefix+template.format(a=a,b=b),'state_set',['SET']))
    for template,roles in [('Było o {a}, będzie o {b}.',['OLD','NEW']),('Stara godzina to {a}, nowa to {b}.',['OLD','NEW']),
        ('Zmiana z {a} na {b}.',['OLD','NEW']),('Godzinę {a} zastąpiła godzina {b}.',['OLD','NEW']),
        ('Nowy termin to {b}, poprzedni to {a}.',['NEW','OLD']),('Teraz {b}, wcześniej {a}.',['NEW','OLD'])]:
        for prefix in prefixes[:2]:train.append(row(prefix+template.format(a=a,b=b),'state_change',roles))
    for template in ['Dodaj do terminu {b} godzin.','Zwiększ ustaloną godzinę o {b}.','Przesunięcie ma wynieść {b} godzin.']:
        train.append(row(template.format(b=b),'state_shift',['DELTA']))
train=list({r['text']:r for r in train}.values())
# Fresh full utterances; never selected by this set during training.
held=[row(t,g,roles) for t,g,roles in [
 ('Witam, znajdziesz chwilę na pogawędkę?','greeting',[]),
 ('Chcę porozmawiać, bez konkretnego zadania.','chat',[]),
 ('Pomóż wymyślić początek krótkiej opowieści.','writing',[]),
 ('Podaj bieżącą godzinę naszego spotkania.','ask_now',[]),
 ('Powiedz, jaki był termin przed zmianą.','ask_before',[]),
 ('Przypomnij, jakie informacje podałem w rozmowie.','recall',[]),
 ('Czy te osoby są ze sobą spokrewnione?','relation',[]),
 ('Nie zmieniaj aktualnych ustaleń.','no_change',[]),
 ('Rozpocznijmy zupełnie nowy temat.','reset',[]),
 ('Poszukaj tego hasła w internecie.','web',[]),
 ('Policz wynik tego wyrażenia.','tool',[]),
 ('Dziękuję, wyjaśnij jeszcze szczegóły.','other',[]),
 ('Spotkanie ma być o 7.','state_set',['SET']),
 ('Proszę, zmień godzinę na 11.','state_set',['SET']),
 ('Stara godzina to 3, nowa to 9.','state_change',['OLD','NEW']),
 ('Nowy termin to 17, poprzedni to 13.','state_change',['NEW','OLD']),
 ('Proszę, zwiększ ustaloną godzinę o 3.','state_shift',['DELTA'])]]
assert not {r['text'] for r in train}&{r['text'] for r in held}
(R/'data.json').write_text(json.dumps(dict(train=train,held_out=held,previous_44_now_rehearsal=True),ensure_ascii=False,indent=2),encoding='utf-8')
(R/'protocol.json').write_text(json.dumps(dict(steps=360,training=len(train),held_out=len(held),old_held_used_as_teaching=True,
    selection='Fixed last step; fresh held data not used for optimizer or checkpoint selection',role_weights=[.2,2,2,2,2],threshold=.85),indent=2),encoding='utf-8')
cached=[]
for r in train:
    y=torch.full((LIMIT,),-100,dtype=torch.long);y[:len(r['roles'])]=torch.tensor([TAGS.index(t) for t in r['roles']])
    cached.append((features(r['text']),GOALS.index(r['goal']),y))
groups={g:[i for i,r in enumerate(train) if r['goal']==g] for g in GOALS}
model=FrameModel();opt=torch.optim.AdamW(model.parameters(),lr=.002)
for step in range(360):
    batch=[cached[rng.choice(groups[g])] for g in GOALS]
    x=torch.stack([r[0] for r in batch]);y=torch.tensor([r[1] for r in batch]);tags=torch.stack([r[2] for r in batch])
    a,b=model(x);loss=F.cross_entropy(a,y)+F.cross_entropy(b.flatten(0,1),tags.flatten(),weight=torch.tensor([.2,2,2,2,2]))
    opt.zero_grad(set_to_none=True);loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.);opt.step()
    if (step+1)%120==0:print(json.dumps(dict(step=step+1,loss=float(loss.detach()))),flush=True)
torch.save(dict(schema='tsi.dialogue.reader/1',weights=model.state_dict()),R/'reader.pt')
reader=ConversationFrameReader(R/'reader.pt');results=[]
for r in held:
    a=reader.read(r['text']);expected={}
    for word,tag in zip(tokens(r['text']),r['roles']):
        if tag!='O':expected.setdefault(tag,[]).append(int(word))
    results.append(dict(**r,actual=a,correct=a['accepted'] and a['goal']==r['goal'] and a['bindings']==expected))
out=dict(total=len(results),correct=sum(r['correct'] for r in results),rows=results)
(R/'check.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(total=len(results),correct=out['correct'])),flush=True)
