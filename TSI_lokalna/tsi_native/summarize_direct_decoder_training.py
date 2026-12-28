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
R=W/'direct-cross-decoder-repair-20261023-v2'
report=json.loads((R/'report.json').read_text(encoding='utf-8'))
assert report['all_protected_correct'] and report['selected_correct']==48
cp=torch.load(R/'candidate.pt',weights_only=True,map_location='cpu')
source_path=W/'joint-rehearsal-protected-v1/candidate.pt'
assert hashlib.sha256(source_path.read_bytes()).hexdigest()==cp['source_checkpoint_sha256']
encoders=restore_joint(torch.load(source_path,weights_only=True,map_location='cpu')).eval()
decoder=CrossAttentionDecoder(context_width=cp['cross_attention_context_width'],**cp['generator_config']);decoder.load_state_dict(cp['generator_weights']);decoder.eval()
runtime=DirectDecoderRuntime(encoders,decoder,Tokenizer.from_str(cp['tokenizer_json']))
qualification=json.loads((W/'direct-cross-decoder-20261023-v2/qualification.json').read_text(encoding='utf-8'))
probes=[{'prompt':r['prompt'],'answer':r['answer']} for r in qualification['changes']]
records=[]
for row in probes:
    full=runtime.answer(row['prompt']);empty=runtime.answer(row['prompt'],ablate_memory=True)
    ok=correct_answer(row,full['text'],full['ended_with_eos']);assert ok,(row,full)
    records.append({**row,'answer_with_encoders':full['text'],'answer_without_encoder_memory':empty['text'],'correct_with_encoders':ok,'correct_without_encoder_memory':correct_answer(row,empty['text'],empty['ended_with_eos'])})
counts=[0,0]
def hook(i):
    def record(*args):counts[i]+=1
    return record
handles=[core.base.embedding.register_forward_pre_hook(hook(i)) for i,core in enumerate(encoders.cores)]
runtime.answer(probes[0]['prompt'])
for h in handles:h.remove()
assert counts==[1,1],counts
verification={'checkpoint_load_passed':True,'encoder_calls_per_answer':counts,'standalone_adapter':False,'controlled_answers':{'correct':report['selected_correct'],'total':report['protected_total']},'held_out_comparison':{'correct':report['held_out_correct'],'total':report['held_out_total']},'reloaded_regression_probes':records,'encoder_parameters':sum(p.numel() for p in encoders.parameters()),'decoder_parameters':sum(p.numel() for p in decoder.parameters()),'checkpoint_sha256':hashlib.sha256((R/'candidate.pt').read_bytes()).hexdigest(),'deployed':False}
(R/'runtime-verification.json').write_text(json.dumps(verification,ensure_ascii=False,indent=2),encoding='utf-8')
lines=['# Trening TSI: dwa enkodery i jeden dekoder — 23.10.2026','','## Stan końcowy','','**Tekst → dwa enkodery → uwaga krzyżowa wewnątrz jednego dekodera → odpowiedź.**','','Osobny adapter i ograniczenie do czterech pośrednich pól zostały usunięte w tym wariancie. Dopasowanie wymiarów 192 → 256 wykonują standardowe projekcje uwagi krzyżowej. Enkodery otrzymują wyłącznie wejście; każdy jest uruchamiany raz na odpowiedź. Dekoder ma dostęp do całej reprezentacji wejścia.','','| Sprawdzenie | Przed | Po |','|---|---:|---:|','| Historyczne zadania o fakty | 31/36 | 36/36 |','| Wcześniejsze odpowiedzi językowe | 10/10 | 10/10 |','| Dodatkowe dwa poprawne przykłady o faktach | 2/2 | 2/2 |','| Łączna kontrola tych odpowiedzi | 43/48 | 48/48 |',f"| Odłożony zestaw porównawczy | 0/12 | {report['held_out_correct']}/{report['held_out_total']} |",'','W historycznej kontroli naprawiono rozróżnienie 9 i 19, aktualnej i poprzedniej godziny, właściciela plecaka oraz powtarzania cyfr. Po szerszym wykryciu regresji przypadki historyczne zostały włączone do powtórek. Wynik 48/48 dotyczy zatem kontroli materiału nauczanego i zachowania wcześniejszych odpowiedzi; nie jest niezależnym sprawdzianem nowych umiejętności. Zestaw 12 przykładów był wielokrotnie używany porównawczo, ale nie w gradientach ani do wyboru checkpointu.','','## Co trenowano','','Najpierw trenowano cały dekoder i jego uwagę krzyżową przy zamrożonych enkoderach. Następnie zamrożono bazową część dekodera i naprawiano uwagę krzyżową parami przeciwnych przypadków, z powtórkami oraz kontrolą zachowania wszystkich wcześniej poprawnych odpowiedzi. Użyto wyłącznie własnych wag TSI.','',f"Enkodery: {verification['encoder_parameters']:,} parametrów. Dekoder: {verification['decoder_parameters']:,} parametrów. W końcowej naprawie uczono {report['protocol']['trainable_parameters']:,} parametrów uwagi krzyżowej.",'','W ocenie faktów dopuszczane są jawnie określone równoważne sformułowania. Zachowane muszą być osoba, wartość oraz rola aktualnej/poprzedniej informacji. Reguły oceny są używane wyłącznie w sprawdzianie; nie tworzą ani nie zastępują odpowiedzi TSI.','','## Odczyt zapisanych wag i stan aplikacji','','Zapis końcowy został ponownie wczytany. Sprawdzono wszystkie dziesięć historycznych przypadków zmiany poprawności oraz po jednym wywołaniu obu enkoderów. Surowe odpowiedzi i próby wyzerowania pamięci enkoderów zapisano w `direct-cross-decoder-repair-20261023-v2/runtime-verification.json`.','','Wariant nie został wdrożony do panelu, MUZ, walidatora ani portable. Wynik na nowych sformułowaniach jest nadal za słaby do zastąpienia działającej wersji. Wagi dotychczasowych wersji pozostają zachowane. Wersja pośrednia osiągnęła 5/12 na odłożonym zestawie, ale nadal miała pięć pogorszeń historycznych; końcowy zapis wybrano według pełnej kontroli pamięci.','','Nazewnictwo: enkodery, uwaga krzyżowa, dekoder, głowica wyjściowa. „Głowica wyjściowa” oznacza ostatnią warstwę dekodera. Pozostałe dawne nazwy w plikach zachowano dla zgodności zapisów.']
(W/'TRENING_DEKODERA_TSI_2026-10-23.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print(json.dumps({k:v for k,v in verification.items() if k!='reloaded_regression_probes'},ensure_ascii=False),flush=True)
