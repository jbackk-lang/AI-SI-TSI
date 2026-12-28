"""Attach TIMDR diagnostics without overwriting application answers or status."""
from timdr_language import assess
from timdr_language_observers import from_meaning_analysis,meaning_observer

def annotate(app,text,result,session):
    # The existing relational reader supplies the matrix. A failed reading
    # remains unknown; text fluency cannot turn it into a verified response.
    validated=result.get('meaning_validation',{})
    analysis=validated.get('matrix')
    query=validated.get('query')
    sentences=result.get('full_sentences')
    if validated.get('source_matrix') and validated.get('candidate_matrix'):
        context=from_meaning_analysis(validated['source_matrix'])
        proposed=validated['candidate_matrix']
        candidate=' '.join(row.get('source','') for row in proposed.get('frames',[]))
        report=assess(context,candidate,dict(frames=proposed.get('frames',[]),relations=proposed.get('relations',[]),complete=proposed.get('complete',False)))
        report['observed_field']='meaning_validation.candidate_matrix'
        report['answer_completely_assessed']=False
        if result.get('suggested_correction'):
            observed=meaning_observer(app.dialogue.meaning)(result['suggested_correction'],context)
            report['correction_diagnostics']=assess(context,result['suggested_correction'],observed,report)
    elif analysis and query and sentences:
        context=from_meaning_analysis(analysis,query)
        candidate=' '.join(sentences)
        observer=meaning_observer(app.dialogue.meaning)
        observation=observer(candidate,context)
        report=assess(context,candidate,observation)
        report['observed_field']='full_sentences'
        report['answer_completely_assessed']=False
    else:
        # Arbitrary assistant/tool wording is deliberately not marked correct.
        # This branch supplies repetition diagnostics only.
        report=assess(dict(facts=[],query={},complete=False),result.get('answer',''),
                      dict(frames=[],complete=False))
        report['observed_field']='answer'
        report['answer_completely_assessed']=False
    return {**result,'timdr_language':report}
