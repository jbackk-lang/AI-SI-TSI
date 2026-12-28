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
R=W/'end-to-end-consolidation-20261023-v3'
report=json.loads((R/'report.json').read_text(encoding='utf-8'))
assert report['all_protected_correct'] and report['selected_correct']==48
cp=torch.load(R/'candidate.pt',weights_only=True,map_location='cpu')
assert cp['format']=='tsi_end_to_end_direct_v1'
encoders=restore_joint(cp['encoder_checkpoint']).eval()
from logic_weight_guard import LogicWeightGuard
logic_guard=LogicWeightGuard(encoders);assert logic_guard.manifest()==cp['frozen_logic_policy']
decoder=CrossAttentionDecoder(context_width=cp['cross_attention_context_width'],**cp['generator_config']);decoder.load_state_dict(cp['generator_weights']);decoder.eval()
runtime=DirectDecoderRuntime(encoders,decoder,Tokenizer.from_str(cp['tokenizer_json']))

probes=[report['outputs'][i] for i in [0,5,20,36,39,47]]
records=[]
for row in probes:
    answer=runtime.answer(row['prompt'])
    ok=correct_answer(row,answer['text'],answer['ended_with_eos'])
    assert ok,(row,answer)
    records.append({'prompt':row['prompt'],'answer':answer['text'],'correct':ok})
verification={'checkpoint_load_passed':True,'reloaded_answers_correct':len(records),'reloaded_answers_total':len(records),'encoder_weight_change_l2':report['encoder_weight_change_l2'],'decoder_weight_change_l2':report['decoder_weight_change_l2'],'checkpoint_sha256':hashlib.sha256((R/'candidate.pt').read_bytes()).hexdigest(),'outputs':records,'frozen_logic_verified':logic_guard.verify(),'deployed':False}
(R/'runtime-verification.json').write_text(json.dumps(verification,ensure_ascii=False,indent=2),encoding='utf-8')
lines=['# Wspólne powtórki TSI — 23.10.2026','','Tekst → dwa enkodery → pamięć tokenów → uwaga krzyżowa w jednym dekoderze → odpowiedź.','','Oba enkodery i cały dekoder trenowano wspólnie. Gradient odpowiedzi przechodzi przez uwagę krzyżową do obu enkoderów. Reprezentacje uczonej sieci są obliczane od nowa; zapisane reprezentacje służą wyłącznie zamrożonemu nauczycielowi do kontroli zachowania wcześniejszych odpowiedzi.','','W tej serii nie dodawano nowego materiału. Wykonano 12 kroków powtórek, z kontrolą wszystkich 48 wcześniejszych odpowiedzi. Macierze schematu słownikowego, przejść i wymagań pozostały zamrożone oraz były sprawdzane po każdym kroku optymalizatora. W razie pogorszenia cofane są enkodery, dekoder, optymalizator i stan losowy; tempo uczenia maleje przy kolejnych odrzuconych seriach.','',f"Zachowane odpowiedzi: {report['selected_correct']}/48. Wybrany krok: {report['selected_step']}.",f"Zmiana wag enkoderów (norma L2 względem punktu startowego): {report['encoder_weight_change_l2']}.",f"Zmiana wag dekodera (norma L2): {report['decoder_weight_change_l2']}.",f"Ponowny odczyt kompletnego zapisu: {len(records)}/{len(records)} odpowiedzi poprawnych.",'','Zapis zawiera razem wagi obu enkoderów i dekodera. Poprzednie wersje pozostają zachowane. Wariant nie został wdrożony do aplikacji ani portable. Ta seria potwierdza przebieg wspólnej nauki i zachowanie znanego materiału; nie mierzy nowych umiejętności językowych.']
(W/'WSPOLNE_POWTORKI_TSI_2026-10-23.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print(json.dumps({k:v for k,v in verification.items() if k!='outputs'},ensure_ascii=False),flush=True)
