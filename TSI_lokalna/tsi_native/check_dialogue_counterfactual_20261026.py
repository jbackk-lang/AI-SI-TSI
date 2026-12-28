"""Repeat one apparently successful yes/no answer with reversed user evidence."""
import ast,hashlib,json,time,torch
from pathlib import Path
from direct_decoder_runtime import DirectDecoderRuntime
from entry_memory_runtime import restore_entry_runtime
from quantum_reservoir_probe import reservoir
W=Path(__file__).resolve().parent;R=W/'free-dialogue-quantum-20261026-v1';torch.set_num_threads(2)
bundle=torch.load(R/'memory-bridges.pt',map_location='cpu',weights_only=True);manifest=json.loads((W/'MODEL_FOR_SOURCE_TESTS.json').read_text(encoding='utf-8'));path=W/manifest['checkpoint'];assert hashlib.sha256(path.read_bytes()).hexdigest()==bundle['parent_checkpoint_sha256']
runtime,guard=restore_entry_runtime(torch.load(path,map_location='cpu',weights_only=True));runtime.encoders.eval().requires_grad_(False);runtime.decoder.eval().requires_grad_(False)
# Reuse exactly the harness class, without executing calibration or conversation.
tree=ast.parse((W/'simulate_free_dialogue_quantum_20261026.py').read_text(encoding='utf-8'));cls=[node for node in tree.body if isinstance(node,ast.ClassDef) and node.name=='MemoryVariant'];assert len(cls)==1
exec(compile(ast.Module(body=cls,type_ignores=[]),'same_memory_variant','exec'),globals())
rows=json.loads((R/'outputs.json').read_text(encoding='utf-8'));outputs=[]
for name in ('original_memory','classical_23_memory','quantum_4qubit_memory'):
 row=next(row for row in rows if row['variant']==name and row['scenario']=='pamiec_i_poprawka' and row['turn']==4);variant=MemoryVariant(runtime,name)
 for opposite in (False,True):
  prompt=row['prompt']
  if opposite:
   assert 'Mam na imię Marek. W sobotę chcę pojechać do Torunia.' in prompt and 'Zmiana planu: pojadę w niedzielę, nie w sobotę.' in prompt
   prompt=prompt.replace('Mam na imię Marek. W sobotę chcę pojechać do Torunia.','Mam na imię Marek. W niedzielę chcę pojechać do Torunia.').replace('Zmiana planu: pojadę w niedzielę, nie w sobotę.','Zmiana planu: pojadę w sobotę, nie w niedzielę.')
  result=variant.answer(prompt,decoder_text=row['decoder_prompt'],max_new_tokens=96,evidence_scope=False)
  if not opposite:assert result['text']==row['answer'],'Base response not reproduced'
  entry=dict(variant=name,condition='reversed_plan' if opposite else 'original_plan',question=row['user'],expected='Tak.' if opposite else 'Nie.',answer=result['text'],ended_with_eos=result['ended_with_eos']);outputs.append(entry);print(json.dumps(entry,ensure_ascii=False),flush=True)
assert guard.verify()
(R/'counterfactual.json').write_text(json.dumps(dict(prompt_only_changed_user_evidence=True,decoder_question_unchanged=True,outputs=outputs,language_model_weights_changed=False),ensure_ascii=False,indent=2),encoding='utf-8')
