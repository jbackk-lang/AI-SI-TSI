"""Reuse a task's formal checker for formative dialogue assessment."""
import re

def check(service,context,text,language,root):
    en=language=='en';t=lambda p,e:e if en else p
    if not isinstance(context,dict):raise ValueError('Nieprawidłowy kontekst zadania.')
    candidate=re.sub(r'^(?:moja odpowied[zź](?: to)?|odpowied[zź]|my answer(?: is)?)\s*[:=]?\s*','',text.strip(),flags=re.I)
    if not candidate or len(candidate)>2000:raise ValueError(t('Wpisz swoją odpowiedź w oknie rozmowy.','Enter your answer in the conversation box.'))
    request=context.get('request',{});endpoint=context.get('endpoint');result=None
    if endpoint=='/api/teacher-task':
        from teacher_tasks import TeacherTasks
        result=TeacherTasks(root/'runtime/teacher_tasks.sqlite').check(dict(id=request.get('id'),answer=candidate,language=language))
    elif endpoint=='/api/triangle':
        from triangle_course import run
        result=run(dict(request,action='check',student_answer=candidate,language=language))
    elif endpoint=='/api/foundations' and request.get('action')=='geometry_teacher' and request.get('shape'):
        result=service.run('foundations',dict(request,mode='check',student_answer=candidate,language=language))
    elif endpoint=='/api/run' and request.get('expression'):
        baseline=request['expression']
        if '=' not in baseline:baseline+='=0'
        result=service.run('academic',dict(task='study_check',mode='steps',baseline=baseline,steps=candidate,domain='real'))
    elif endpoint=='/api/academic' and request.get('task')=='integral' and not any(request.get(k) for k in ('lower','upper','a','b')):
        result=service.run('academic',dict(task='study_check',mode='primitive',expression=request.get('expression',''),candidate=candidate))
    if not isinstance(result,dict):return dict(status='needs_clarification',answer=t('Wczytaj konkretne zadanie i podaj swoją odpowiedź. Dla tego widoku użyj sprawdzania w panelu zadania.','Load a specific exercise and provide your answer. For this view, use checking in the exercise panel.'),answer_method='assessment_needs_task')
    correct=result.get('student',{}).get('correct')
    if correct is None and result.get('status')=='checked':correct=result.get('correct')
    if correct is True and result.get('completed') is False:return dict(status='needs_clarification',answer=t('Ten krok jest poprawny. Dokończ rozwiązanie, zanim ocenimy całą odpowiedź.','This step is correct. Finish the solution before the complete answer is assessed.'),answer_method='assessment_incomplete')
    if not isinstance(correct,bool):return dict(status='needs_clarification',answer=result.get('answer') or result.get('message') or t('Doprecyzuj zapis; ocena nie została wystawiona.','Clarify the notation; it has not been graded.'),answer_method='assessment_unresolved')
    answer=t('Odpowiedź jest poprawna.','Your answer is correct.') if correct else t('W tej próbie jest błąd. Sprawdź dane i wykonaj jeszcze jeden krok.','There is an error in this attempt. Check the givens and take one more step.')
    feedback=result.get('student',{}).get('feedback') or result.get('answer') or result.get('message')
    if isinstance(feedback,str) and feedback.strip():answer+='\n'+feedback
    if result.get('first_issue'):answer+='\n'+t('Pierwszy problem: ','First issue: ')+str(result['first_issue'])[:700]
    return dict(status='contextual_help',answer=answer,student=dict(correct=correct),assessment=dict(assessed=True,method='formal_task_checker',candidate=candidate),answer_method='student_answer_check')
