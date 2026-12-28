"""New TSI reader, isolated from specialist mathematical tool imports."""
from pathlib import Path
import json,re,sys
ROOT=Path(__file__).resolve().parent

def run(request):
    text=request.get('description','')
    if not isinstance(text,str) or not 1<=len(text.strip())<=1500:
        return None
    application=ROOT.parents[1]
    if str(application) not in sys.path:sys.path.append(str(application))
    from tsi_shared.tasks import TaskService
    if not hasattr(run,'_task_service'):run._task_service=TaskService(application)
    planned=run._task_service.reply(text,request.get('task_context'),session='validator',language=request.get('response_language',request.get('language','pl')))
    if planned is not None:return planned
    from plan_reader import parse,fold
    from language_constraints import LanguageConstraintSolver
    # The same trained operation/argument reader used by the current general TSI.
    from operand_reader import OperandReader
    learned=OperandReader(ROOT).read(text)
    if learned is not None:
        sys.path.insert(0,str(ROOT/'modules'))
        from tsi_scientific import work
        calculation=work('evaluate '+learned['expression'])
        return dict(task_kind='language_solver_bridge',input=text,status='solved',verified=True,
            native_reader={'version':2,'reader':'TSI universal','model_id':learned['model_id']},
            learned_reading=learned,expression=learned['expression'],calculation=calculation,
            language_validation={'status':'model_confirmed','executed':True,'expression':learned['expression'],'roles':[{'role':'left_operand','value':learned['values'][0]},{'role':'right_operand','value':learned['values'][1]}]},
            answers=[dict(text=calculation['answer'],meaning_preserved=True)],
            verification={'exact_calculation':calculation['validation']['status']=='verified','interpretation':'learned_binary_operation_and_pointers'})
    frame=parse(text)
    starts=bool(re.match(r'^(?:(?:nie|do not|please|prosze|could you|can you|first)\s+)*(?:dodaj|dolicz|odejmij|odlicz|pomnoz|przemnoz|podziel|rozdziel|add|subtract|multiply|divide|kupiono|i bought|you bought|someone bought)\b',fold(text)))
    if frame is not None or starts:
        from skill_head import SkillHead
        proposal=SkillHead(ROOT).predict(text)
        checked=LanguageConstraintSolver().solve(text,proposal)
        out=dict(task_kind='language_solver_bridge',input=text,reading=dict(frame=checked.get('frame',frame)),native_reader={'version':1,'reader':'TSI universal','model_id':proposal['model_id']},language_validation=checked)
        if checked['status']!='confirmed':
            return out|dict(status='needs_clarification',issues=checked['issues'],verified=False)
        sys.path.insert(0,str(ROOT/'modules'))
        from tsi_scientific import work
        try:calculation=work('evaluate '+checked['expression'])
        except ValueError as error:
            return out|dict(status='needs_clarification',issues=[{'message':str(error)}],verified=False)
        checked['executed']=True
        return out|dict(status='solved',verified=True,expression=checked['expression'],calculation=calculation,answers=[dict(text=calculation['answer'],meaning_preserved=True)],verification={'full_clause_coverage':True,'roles_preserved':True,'exact_calculation':calculation['validation']['status']=='verified'})
    # An explicit source/question pair is required; no facts are invented.
    m=re.fullmatch(r'(?is)\s*(?:Read|Przeczytaj|Tekst):\s*(.+?)\s*\n\s*(?:Question|Pytanie):\s*(.+?)\s*',text)
    if m:
        from context_reader_service import TransformerContextService
        result=TransformerContextService(ROOT).answer(m[1],m[2])
        out=dict(task_kind='language_solver_bridge',input=text,native_reader={'version':1,'reader':'TSI universal'})
        if result is None:
            return out|dict(status='needs_clarification',verified=False,issues=[dict(message='Nie potwierdzono pełnego odczytu tekstu i pytania. / The source and question could not be fully interpreted.')])
        return out|dict(status='solved',verified=True,answers=[dict(text=result['answer'],meaning_preserved=True)],context_transformer=result,source=m[1],verification={'source_bound':True,'state':result['state'],'audit':result['audit']})
    return None

if __name__=='__main__':
    import torch
    torch.set_num_threads(1)
    try:print(json.dumps(run(json.load(sys.stdin)),ensure_ascii=True,allow_nan=False))
    except Exception as error:
        import errno
        transient=isinstance(error,OSError) and (error.errno in (errno.EAGAIN,errno.EBUSY,errno.EACCES) or getattr(error,'winerror',None) in (5,32,33))
        print(json.dumps({'error':str(error),'error_kind':'transient_storage' if transient else 'application'},ensure_ascii=True));sys.exit(1)
