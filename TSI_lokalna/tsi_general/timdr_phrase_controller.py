"""TIMDR-controlled use of the installed learned phrase-order generator."""
from timdr_language import assess,digest
from timdr_language_observers import from_meaning_analysis

def compose(composer,source,analysis,chunks,features,surface):
    context=from_meaning_analysis(analysis);stamp=digest(context)
    attempts=[];seen=set();previous=None
    # Widen the neural search only after the original beam has no valid output.
    # Always preserve grammar, modifiers and conditions checked by the reader.
    for beam in (3,6):
        try:plans=composer.model.plans(features(chunks).unsqueeze(0),beam=beam)
        except (ValueError,RuntimeError,KeyError):
            return dict(status='fallback',reason='model_search_failed',attempts=attempts)
        for score,path in plans:
            candidate=surface(chunks,path)
            if candidate is None or candidate in seen:continue
            seen.add(candidate)
            observed=composer.meaning.analyze(candidate,entity_context=analysis.get('entity_context'))
            report=assess(context,candidate,dict(frames=observed['frames'],complete=observed['complete']),previous)
            audit=composer.meaning.audit(source,candidate,entity_context=analysis.get('entity_context'))
            attempts.append(dict(state=audit['state'],candidate=candidate,beam=beam,
                                 model_score=float(score),timdr_language=report))
            if digest(context)!=stamp:raise RuntimeError('Source matrix changed during generation')
            if audit['state']=='supported' and report['verified']:
                return dict(status='generated',sentence=candidate,model_id=composer.meta['model_id'],
                    attempts=attempts,source=source,scope='learned_order_of_validated_source_phrases',
                    timdr_control=dict(active=True,method='matrix_verified_neural_phrase_search',
                        beam_used=beam,context_sha256=stamp,weights_changed=False))
            previous=report
    return dict(status='fallback',reason='no_matrix_verified_plan',attempts=attempts,
                timdr_control=dict(active=True,context_sha256=stamp))
