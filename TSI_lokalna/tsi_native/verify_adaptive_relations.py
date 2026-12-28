from pathlib import Path
import sys,json,hashlib,torch
from tokenizers import Tokenizer
W=Path(__file__).resolve().parent;R=W/'end-to-end-relations-adaptive-20261023-v1';sys.path.append((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
from cross_attention_decoder import CrossAttentionDecoder
from direct_decoder_runtime import DirectDecoderRuntime
from fact_answer_rubric import correct_answer
from logic_reference import check_answer
from audit_relational_reference import controlled_frame

torch.set_num_threads(1)
report=json.loads((R/'report.json').read_text(encoding='utf-8'));cp=torch.load(R/'candidate.pt',weights_only=True,map_location='cpu')
source=restore_joint(cp['encoder_checkpoint']).eval();decoder=CrossAttentionDecoder(context_width=cp['cross_attention_context_width'],**cp['generator_config']);decoder.load_state_dict(cp['generator_weights']);decoder.eval();runtime=DirectDecoderRuntime(source,decoder,Tokenizer.from_str(cp['tokenizer_json']))
rows=report['known_logic_outputs'];rows=[r for p in rows for r in p['outputs']] if rows and 'outputs' in rows[0] else rows
reference=[]
for row in rows+report['held_out']:
 frame=controlled_frame(row['prompt']);checked=check_answer(frame,row['generated']);reference.append({'prompt':row['prompt'],**checked})
 assert checked['correct']==row['correct'],(row,checked)
probes=[report['outputs'][i] for i in [0,20,36,39,47]]+[r for r in rows if r['correct']][:3]
reloaded=[]
for row in probes:
 answer=runtime.answer(row['prompt']);ok=correct_answer(row,answer['text'],answer['ended_with_eos']);assert ok,(row,answer)
 reloaded.append({'prompt':row['prompt'],'generated':answer['text'],'correct':ok})
base=torch.load(W/'end-to-end-consolidation-20261023-v3/candidate.pt',weights_only=True,map_location='cpu')['encoder_checkpoint']['weights'];weights=cp['encoder_checkpoint']['weights'];matrix_changes=[]
for n,v in weights.items():
 if '.matrix_schema.' in n:
  delta=(v-base[n]).float();matrix_changes.append({'name':n,'changed_elements':int((delta!=0).sum()),'change_l2':float(delta.norm()),'max_abs_change':float(delta.abs().max())})
out={'checkpoint_reload_passed':True,'reload_correct':len(reloaded),'reload_total':len(reloaded),'reference_checked_answers':reference,'matrix_changes':matrix_changes,'reloaded':reloaded,'checkpoint_sha256':hashlib.sha256((R/'candidate.pt').read_bytes()).hexdigest(),'deployed':False}
(R/'runtime-verification.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
lines=['# TSI — wspólny trening relacji z dostrajaniem macierzy, 23.10.2026','','Oba enkodery, dekoder i macierze schematu dopuszczono do uczenia. Macierze mają miękkie odniesienie do stanu początkowego zamiast wymogu identyczności wag. Uczona reprezentacja enkoderów jest obliczana na nowo z gradientem w każdej aktualizacji.','','Materiał: 44 pary, 88 przykładów nauczanych. Zamiany osób i kolorów, kolejność faktów, aktualna/poprzednia godzina i obojętne dopiski. Wcześniejsze 16 prób logicznych włączono do nauki i wyboru zapisu; ich poprawa jest wynikiem na nauczanym materiale. Osobne 12 nowych zdań wykluczono z gradientów i wyboru wag.','','| Kontrola | Przed | Po |','|---|---:|---:|',f"| Wcześniejsze odpowiedzi | 48/48 | {report['selected_correct']}/48 |",f"| Nauczane próby logiczne | {report['known_logic_initial_correct']}/16 | {report['known_logic_selected_correct']}/16 |",f"| Nowe zdania poza nauką i wyborem wag | {report['fresh_initial_correct']}/12 | {report['held_out_correct']}/12 |",'',f"Wybrany krok: {report['selected_step']}. Ponowne wczytanie całego zapisu: {len(reloaded)}/{len(reloaded)} odpowiedzi poprawnych.",'','Referencja logiczna działa na jawnych tabelach faktów, nie na odpowiedziach modelu. Rozróżnia wynik jednoznaczny, sprzeczne fakty i brak informacji. Etykiety wszystkich 100 przykładów sprawdzono względem takich tabel; dla przewidzianej odpowiedzi zapisano ślad faktów. Konstrukcja tabel dla tej próby opisuje kontrolowany generator danych, nie dowolny język naturalny. Referencja nie zastępuje surowej odpowiedzi TSI.','','Zmiany poszczególnych macierzy i pełne odpowiedzi znajdują się w runtime-verification.json. Zapis nie został wdrożony do aplikacji ani portable. Poprzedni wariant pozostaje zachowany.']
(W/'TRENING_RELACJI_TSI_2026-10-23.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print(json.dumps({'reload_correct':len(reloaded),'protected':report['selected_correct'],'known_logic_before':report['known_logic_initial_correct'],'known_logic_after':report['known_logic_selected_correct'],'fresh_before':report['fresh_initial_correct'],'fresh_after':report['held_out_correct'],'matrix_changes':matrix_changes},ensure_ascii=False),flush=True)
