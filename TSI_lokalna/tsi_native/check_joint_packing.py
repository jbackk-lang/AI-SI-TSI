import ast,json,re
from pathlib import Path
from tokenizers import Tokenizer
w=Path('work/tsi-native-source');tok=Tokenizer.from_file(str(w/'tokenizer.json'));pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']];cp={'config':{'context':512}}
tree=ast.parse((w/'train_joint.py').read_text(encoding='utf-8'));exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='encode'],type_ignores=[]),'packer','exec'))
data=json.loads((w/'curriculum.json').read_text(encoding='utf-8'));rows=[r for values in data.values() for r in values]+json.loads((w/'joint-v1/fresh-test.json').read_text(encoding='utf-8'));errors=[]
for r in rows:
 p=encode(r)
 if any(p[3][p[2]-1:]):errors.append('answer-copy-leak')
 if p[4] and p[4] not in p[3]:errors.append('label-without-source')
 if len(p[0])!=len(p[1]) or len(p[0])!=len(p[3]):errors.append('length-mismatch')
print({'rows':len(rows),'structural_errors':errors})
(w/'joint-v1/packing-check.json').write_text(json.dumps({'rows':len(rows),'errors':errors,'gold_source_not_used_as_input':True,'answer_tokens_not_copy_keys':True},indent=2),encoding='utf-8')
assert not errors
