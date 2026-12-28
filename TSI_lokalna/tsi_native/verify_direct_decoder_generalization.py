from pathlib import Path
import sys,json,hashlib
import torch
from tokenizers import Tokenizer
W=Path(__file__).resolve().parent;sys.path.append((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
from cross_attention_decoder import CrossAttentionDecoder
from direct_decoder_runtime import DirectDecoderRuntime
from fact_answer_rubric import correct_answer
torch.set_num_threads(1)
R=W/'direct-cross-decoder-generalization-20261023-v1'
report=json.loads((R/'report.json').read_text(encoding='utf-8'))
assert report['all_protected_correct'] and report['selected_correct']==48
cp=torch.load(R/'candidate.pt',weights_only=True,map_location='cpu')
source_path=W/'joint-rehearsal-protected-v1/candidate.pt'
assert hashlib.sha256(source_path.read_bytes()).hexdigest()==cp['source_checkpoint_sha256']
encoders=restore_joint(torch.load(source_path,weights_only=True,map_location='cpu')).eval()
decoder=CrossAttentionDecoder(context_width=cp['cross_attention_context_width'],**cp['generator_config']);decoder.load_state_dict(cp['generator_weights']);decoder.eval()
runtime=DirectDecoderRuntime(encoders,decoder,Tokenizer.from_str(cp['tokenizer_json']))

data=json.loads((R/'dataset.json').read_text(encoding='utf-8'))
probes=[pair[0] for pair in data['balanced_pairs'][::8]]
records=[]
for row in probes:
    answer=runtime.answer(row['prompt'])
    records.append({**row,'generated':answer['text'],'correct':correct_answer(row,answer['text'],answer['ended_with_eos'])})
counts=[0,0]
def hook(i):
    def record(*args):counts[i]+=1
    return record
handles=[core.base.embedding.register_forward_pre_hook(hook(i)) for i,core in enumerate(encoders.cores)]
runtime.answer(probes[0]['prompt'])
for h in handles:h.remove()
assert counts==[1,1],counts
out={'checkpoint_load_passed':True,'encoder_calls_per_answer':counts,'standalone_adapter':False,'training_probe_correct':sum(r['correct'] for r in records),'training_probe_total':len(records),'training_probes':records,'checkpoint_sha256':hashlib.sha256((R/'candidate.pt').read_bytes()).hexdigest(),'deployed':False}
(R/'runtime-verification.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
text=f"""# Kontynuacja treningu TSI — 23.10.2026

Przepływ: tekst → dwa zamrożone enkodery → pamięć tokenów → uwaga krzyżowa wewnątrz jednego dekodera → odpowiedź.

Uczono {report['protocol']['trainable_parameters']:,} parametrów uwagi krzyżowej. Pozostałe wagi zachowano. Dodano 128 przykładów w 64 parach, z różnymi właścicielami, kolorami, kolejnością faktów oraz poprzednią i aktualną godziną. Każda aktualizacja obejmowała również powtórki wcześniejszych faktów i odpowiedzi językowych.

| Kontrola | Przed | Po |
|---|---:|---:|
| Zachowanie wcześniej opanowanych odpowiedzi | 48/48 | {report['selected_correct']}/48 |
| Nowe zdania, inne osoby i sformułowania | {report['fresh_initial_correct']}/12 | {report['held_out_correct']}/12 |

Nowe 12 zdań nie uczestniczyło w gradientach ani wyborze wag. Wynik 48/48 dotyczy znanego materiału. Odpowiedzi oceniano według wcześniej ustalonych reguł zachowania osoby, koloru, godziny i roli czasowej. Reguły nie generują odpowiedzi.

Przeprowadzono 120 kroków z kontrolą co 30. Każde pogorszenie chronionej odpowiedzi powodowało przywrócenie wag, optymalizatora i stanu losowego oraz zmniejszenie tempa uczenia. Wybrany krok: {report['selected_step']}. Pełny przebieg i surowe odpowiedzi znajdują się w report.json.

Po ponownym wczytaniu wag próba ośmiu nauczanych przykładów dała {out['training_probe_correct']}/8. Każdy enkoder wykonano raz na odpowiedź. Osobny adapter nie jest używany. Wariant nie został wdrożony do aplikacji ani portable; poprzednie wagi pozostają zachowane.
"""
(W/'KONTYNUACJA_TRENINGU_TSI_2026-10-23.md').write_text(text,encoding='utf-8')
print(json.dumps({k:v for k,v in out.items() if k!='training_probes'},ensure_ascii=False),flush=True)
