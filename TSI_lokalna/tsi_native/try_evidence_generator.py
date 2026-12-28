"""Exercise the rebuilt neural source-to-answer path directly."""
import argparse,hashlib,json
from pathlib import Path
import torch
from evidence_generator import load_evidence_generator, answer_source

def show_sensor(sensor):
    labels={'formal_expression':'wyrażenie logiczne','missing_argument':'wyznaczanie niewiadomej',
            'formal_input_validation':'poprawność danych logicznych','free_language_interpretation':'swobodna wypowiedź — poza formalną kontrolą'}
    states={'T':'potwierdzone użycie i zgodność','F':'sprzeczność z obliczeniem','U':'nierozstrzygnięte'}
    print('Kontrola logiki:',states.get(sensor['state'],sensor['state']))
    print('Zakres kontroli:',labels.get(sensor['scope'],sensor['scope']))
    if 'operator_calls' in sensor:print('Wywołania operatorów:',sensor['operator_calls'])

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--checkpoint',type=Path)
    parser.add_argument('--text')
    parser.add_argument('--question')
    parser.add_argument('--logic',help='Formal expression, optionally containing X')
    parser.add_argument('--result',help='Known T/F/U result for an expression containing X')
    parser.add_argument('--logic-mode',choices=('binary','ternary'))
    args=parser.parse_args()
    torch.set_num_threads(2)
    if args.logic:
        from mandatory_logic_runtime import MandatoryLogic
        logic=MandatoryLogic()
        mode=args.logic_mode or 'ternary'
        result=logic.missing(args.logic,args.result,mode=mode) if args.result else logic.solve(args.logic,mode=mode)
        print('TSI:',result['text'])
        print('Obliczenie: zamrożony moduł logiki TSI')
        print('Tryb:',mode)
        show_sensor(result['logic_sensor'])
        return
    if args.checkpoint is None:
        root=Path(__file__).resolve().parent
        manifest=json.loads((root/'EVIDENCE_GENERATOR_FOR_TESTS.json').read_text(encoding='utf-8-sig'))
        args.checkpoint=(root/manifest['checkpoint']).resolve()
        if not args.checkpoint.is_relative_to(root) or hashlib.sha256(args.checkpoint.read_bytes()).hexdigest()!=manifest['sha256']:
            raise ValueError('Checkpoint provenance mismatch')
    model,tok=load_evidence_generator(args.checkpoint)
    from logic_first_evidence_runtime import LogicFirstEvidenceRuntime
    runtime=LogicFirstEvidenceRuntime(model,tok)
    while True:
        text=args.text or input('Tekst (pusty kończy): ').strip()
        if not text:break
        question=args.question or input('Pytanie: ').strip()
        try:
            result=runtime.answer(text,question,logic_mode=args.logic_mode)
            print('TSI:',result['text'])
            if result.get('error'):print('Doprecyzuj:',result['error'])
            print('Ścieżka:',result['answer_path'])
            if result.get('logic_sensor'):show_sensor(result['logic_sensor'])
        except ValueError as error:print(error)
        if args.text or args.question:break

if __name__=='__main__':main()
