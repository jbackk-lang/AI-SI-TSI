from pathlib import Path
import sys,json,types
W=Path(__file__).resolve().parent;sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
import torch
from tokenizers import Tokenizer
from question_matrix_dual import QuestionMatrixDual
torch.set_num_threads(2);cp=torch.load(W/'joint-rehearsal-protected-v1/candidate.pt',weights_only=True,map_location='cpu');tok=Tokenizer.from_str(cp['tokenizer_json']);obj=types.SimpleNamespace(_tokenizer=tok,_question_role_cache={})
results=[]
for prompt in ['Co znaczy programowanie?','[S1] Ania ma czerwony plecak.\n[S2] Tomek ma niebieski plecak.\nJaki plecak ma Ania?','[S1] Ania ma czerwony plecak.\nPytanie: Jaki plecak ma Ania?']:
 enc=tok.encode(prompt);ids=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+enc.ids+[tok.token_to_id('[ASSISTANT]')];x=torch.tensor([ids]);mask=QuestionMatrixDual.question_roles(obj,x,torch.tensor([len(ids)]));chosen=[v for v,m in zip(ids,mask[0].tolist()) if m];text=tok.decode(chosen)
 assert tok.token_to_id('[ASSISTANT]') not in chosen and len(chosen)>1
 if '[S1]' in prompt:assert 'czerwony' not in text and 'Ania' in text
 if 'Pytanie:' in prompt:
  span=(prompt.index('Jaki'),len(prompt));expected=[i+2 for i,(a,z) in enumerate(enc.offsets) if z>span[0] and a<span[1]]
  assert mask[0].nonzero().flatten().tolist()==expected
 results.append({'prompt':prompt,'read_question':text})
(W/'natural-question-roles-validation-20261023.json').write_text(json.dumps({'checks':results,'passed':True},ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({'passed':True,'checks':results},ensure_ascii=False))
