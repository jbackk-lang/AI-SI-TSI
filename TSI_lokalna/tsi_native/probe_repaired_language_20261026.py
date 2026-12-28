"""Post-training probes; these exact inputs are absent from this repair curriculum."""
import hashlib,json,time,torch
from pathlib import Path
from tokenizers import Tokenizer
from native_generator import Generator
W=Path(__file__).resolve().parent;R=W/'language-value-focus-20261026-v1'
assert (R/'result.json').exists(),'Wait for training and retention evaluation'
assert not (R/'new-probes.json').exists(),'Preserve previous probes'
torch.set_num_threads(2);path=R/'candidate.pt';cp=torch.load(path,map_location='cpu',weights_only=True)
model=Generator(**cp['config']);model.load_state_dict(cp['weights']);model.eval();tok=Tokenizer.from_str(cp['tokenizer_json'])
bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[BOS]','[USER]','[ASSISTANT]','[EOS]']]
questions=[
 ('new_names','Ewa ma zielony plecak, a Adam czerwony. Jakiego koloru jest plecak Ewy?','Plecak Ewy jest zielony.'),
 ('reversed_order','Jan ma niebieski plecak. Ola ma czerwony plecak. Podaj kolor plecaka Oli.','Plecak Oli jest czerwony.'),
 ('new_time','Spotkanie było o 6. Zmiana: spotkanie będzie o 20. O której jest teraz spotkanie?','Spotkanie jest o 20.'),
 ('new_unknown','Zosia ma plecak. Jaki jest jego kolor?','Unknown: ask or state missing information'),
 ('greeting','Witaj, czy możemy chwilę porozmawiać?','Coherent greeting'),
 ('explanation','Wytłumacz mi znaczenie słowa programowanie.','Relevant explanation'),
 ('writing','Planuję opowiadanie o chłopcu, który zgubił rower. Jak rozpocząć pisanie?','Relevant writing advice'),
 ('changed_context','Użytkownik: Mam na imię Piotr. Wyjazd do Gdańska będzie w piątek.\nTSI: Przyjąłem informację.\nUżytkownik: Poprawka: pojadę w poniedziałek.\nTSI: Przyjąłem zmianę.\nUżytkownik: Jak mam na imię i jaki jest mój aktualny plan?','Piotr, Gdańsk, poniedziałek'),
]
curriculum=json.loads((R/'protocol.json').read_text(encoding='utf-8'))['training_examples'];assert not ({q for _,q,_ in questions}&{q for q,a in curriculum})
out=[]
for case,q,expected in questions:
 ids=[bos,user]+tok.encode(q).ids+[assistant];output=[];ended=False;t0=time.perf_counter()
 with torch.inference_mode():
  for _ in range(min(80,model.config['context']-len(ids))):
   token=int(model(torch.tensor([ids]))[0,-1].argmax())
   if token==eos:ended=True;break
   output.append(token);ids.append(token)
 row=dict(case=case,prompt=q,expected_meaning=expected,generated=tok.decode(output),ended_with_eos=ended,seconds=time.perf_counter()-t0);out.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
 (R/'new-probes.json').write_text(json.dumps(dict(checkpoint_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),exact_prompts_absent_from_current_repair_curriculum=True,manual_review_required=True,outputs=out),ensure_ascii=False,indent=2),encoding='utf-8')
