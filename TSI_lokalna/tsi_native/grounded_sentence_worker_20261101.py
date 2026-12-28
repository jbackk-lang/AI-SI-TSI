"""Pinned, read-only native inference worker. One model per application process."""
import hashlib,json,sys
from pathlib import Path
import torch
from context_span_reader_20261101 import load_student
from grounded_sentence_20261101 import reply

def main():
    manifest=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    checkpoint=Path(manifest['checkpoint'])
    if hashlib.sha256(checkpoint.read_bytes()).hexdigest()!=manifest['sha256']:
        raise ValueError('Pinned grounded model checksum mismatch')
    torch.set_num_threads(2)
    model=load_student(torch.load(checkpoint,map_location='cpu',weights_only=True)).eval()
    for line in sys.stdin:
        request=json.loads(line)
        try:
            operation=request.get('operation')
            if operation:
                from native_source_commands_20261101 import execute
                result=execute(model,operation,request['context'],request.get('question',''),request.get('language','pl'))
            else:result=reply(model,request['question'],request['context'],request.get('language','pl'))
            if result is not None:
                result['model_id']=manifest['model_id']
                result['model_input_features']=dict(relation_channels=model.lexical_features.width if hasattr(model,'lexical_features') else 0,
                    definition_channels=model.context_reader['semantic'].in_features if 'semantic' in model.context_reader else 0,
                    scope='conditioned_language_encoder')
            response=dict(id=request['id'],result=result)
        except Exception as error:
            response=dict(id=request['id'],error=type(error).__name__)
        print(json.dumps(response,ensure_ascii=True),flush=True)

if __name__=='__main__':main()
