"""Fresh retrieval challenges; never used to fit or select this checkpoint."""
from pathlib import Path
import hashlib,json,torch,sys
from entry_memory_runtime import restore_entry_runtime,entry_layout,lexical_vectors
W=Path(__file__).resolve().parent;R=Path(sys.argv[1]) if len(sys.argv)>1 else W/'entry-address-training-20261025-v1';torch.set_num_threads(2)
cases=[]
def add(label,sources,question,expected):cases.append(dict(label=label,sources=sources,question=question,expected_entries=expected))
add('unknown_name',['Nefir to minerał.','Trem to urządzenie.'],'Powiedz, co tutaj oznacza nefir.',[0])
add('unknown_name_reverse',['Trem to urządzenie.','Nefir to minerał.'],'Zacytuj informację o nefir.',[1])
add('uppercase',['Nefir to minerał.'],'Wyjaśnij NEFIR.',[0])
add('english_query',['Nefir is a mineral.','Trem is a device.'],'What does nefir mean here?',[0])
add('english_multiword',['Steam engine is a machine.','Electric engine is another machine.'],'Explain steam engine.',[0])
add('multiword',['Silnik parowy to urządzenie.','Silnik elektryczny to inne urządzenie.'],'Wyjaśnij silnik parowy.',[0])
add('contradiction',['Nefir to minerał.','Nefir to urządzenie.'],'Co oznacza nefir?',[0,1])
add('consistent_repeat',['Nefir to minerał.','Nefir to minerał.'],'Wyjaśnij nefir.',[0,1])
for word,other in [('most','mostek'),('kot','kotek'),('para','parasol'),('rama','ramka')]:
 add('prefix_missing_'+word,[other.capitalize()+' to rzecz.'],'Co oznacza '+word+'?',[])
 add('prefix_present_'+word,[other.capitalize()+' to rzecz.',word.capitalize()+' to inna rzecz.'],'Co oznacza '+word+'?',[1])
for key,query in [('młyn','młyna'),('zamek','zamku'),('pióro','pióra'),('ogród','ogrodu'),('silnik parowy','silnika parowego'),('wartość bezwzględna','wartości bezwzględnej')]:
 add('inflection_'+key,[key.capitalize()+' to pojęcie opisane w notatce.','Nefir to inne pojęcie.'],'Podaj znaczenie '+query+'.',[0])
add('no_asked_word',['Nefir to minerał.'],'Co oznacza?',[])
add('unrelated_ambiguity',['Trem to urządzenie.','Trem to minerał.','Nefir to substancja.'],'Jak rozumiesz nefir?',[2])
assert len(cases)==24
path=R/'candidate.pt';raw=torch.load(path,map_location='cpu',weights_only=True);runtime,_=restore_entry_runtime(raw)
source=runtime.encoders.eval();address=runtime.decoder.entry_address.eval();tok=source._tokenizer;answers=[]
with torch.no_grad():
 for case in cases:
  prompt='Rozmowa TSI. Cel: other.\nŹródło [S1]: brak.\nŹródło [S2]: '+' '.join(case['sources'])+'\nUżytkownik: '+case['question']
  enc=tok.encode(prompt);ids=torch.tensor([tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+enc.ids+[tok.token_to_id('[ASSISTANT]')])
  question,entries=entry_layout(source,ids,len(ids));probabilities=[]
  for entry in entries:
   q,k=lexical_vectors(source,question,entry['key']);probabilities.append(float(address(q,k).sigmoid()))
  selected=[i for i,p in enumerate(probabilities) if p>.5]
  answers.append({**case,'selected_entries':selected,'probabilities':probabilities,'correct':selected==case['expected_entries']})
result=dict(checkpoint_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),correct=sum(r['correct'] for r in answers),total=len(answers),inflections_correct=sum(r['correct'] for r in answers if r['label'].startswith('inflection')),inflections_total=6,scope='Relevant-entry retrieval only, not generated answers',used_for_training_or_checkpoint_selection=False,answers=answers,production_changed=False)
(R/'fresh-address-challenges.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in result.items() if k!='answers'}));print(json.dumps([r for r in answers if not r['correct']],ensure_ascii=False))
