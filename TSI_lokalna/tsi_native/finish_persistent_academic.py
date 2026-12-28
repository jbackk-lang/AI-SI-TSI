from pathlib import Path
import shutil
p=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/integrated_math/backend.py')))
text=p.read_text(encoding='utf-8');old='def academic(request):\n'
if "def academic(request):\n if os.environ.get('TSI_INLINE_MATH')=='1':" not in text:
 assert old in text;shutil.copy2(p,p.with_name('backend.before-persistent-academic.py'))
 text=text.replace(old,old+" if os.environ.get('TSI_INLINE_MATH')=='1':\n  from academic import run\n  return run(request)\n",1);p.write_text(text,encoding='utf-8')
print('Academic worker shares initialized mathematical runtime',flush=True)
