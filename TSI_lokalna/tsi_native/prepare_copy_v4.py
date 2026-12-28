from pathlib import Path
import shutil
w=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_native')));out=w/'source-copy-v4';out.mkdir(exist_ok=True)
src=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/training/native-source-dialogue-2026-10-20/source-copy-v3')))
for name in ['native_generator.py','copy_head_shift.py','tokenizer.json','curriculum.json']:shutil.copy2(src/name,out/name)
s=(w/'train_copy_shift.py').read_text(encoding='utf-8-sig')
s=s.replace('def pack(row):','def copy_boundary(row, default):\n # Restrict pointer keys to the supplied material; question remains visible to the native encoder.\n marker="\\nPytanie:"\n if marker not in row["prompt"]:return default\n material=row["prompt"].split(marker,1)[0]\n return 2+len(tok.encode(material).ids)+1\n\ndef pack(row):')
s=s.replace('len(prefix)\ncapture=', 'copy_boundary(row,len(prefix))\ncapture=')
s=s.replace('pfx=min(len(prefix),x.shape[1])','pfx=min(copy_boundary(row,len(prefix)),x.shape[1])')
s=s.replace("'native_weights_frozen_for_copy_training':True", "'source_only_pointer_mask':True,'native_weights_frozen_for_copy_training':True")
(out/'train_copy_masked.py').write_text(s,encoding='utf-8')
print('Prepared source-only pointer experiment; same training and development splits')
