"""Bounded answer recovery shared by local routing and external sources."""
import hashlib
import re


def quality(result, question=''):
    """Detect observable decoding failures; this is not a truth classifier."""
    issues = []
    answer = result.get('answer')
    if not isinstance(answer, str):
        if result.get('status') in ('generation_error', 'source_generation_error'):
            issues.append('generation_failed')
        return dict(ok=not issues, issues=issues)
    if not answer.strip():
        issues.append('empty_answer')
    if '\ufffd' in answer or any(0xD800 <= ord(c) <= 0xDFFF for c in answer):
        issues.append('invalid_unicode')
    metadata = [result]
    for key in ('generation', 'decoder', 'native_generation', 'generation_details'):
        if isinstance(result.get(key), dict):
            metadata.append(result[key])
    if any(r.get('utf8_valid') is False for r in metadata):
        issues.append('invalid_utf8')
    if any(r.get('termination') in ('token_budget', 'timeout', 'cancelled') or
           r.get('truncated') is True for r in metadata):
        issues.append('incomplete_generation')
    if result.get('status') in ('generation_error', 'source_generation_error'):
        issues.append('generation_failed')
    # Do not reinterpret source quotations or exact mathematical/tool outputs.
    literal = bool(result.get('execution_record') or result.get('output_verified') is True or
                   result.get('time_result') or result.get('source') == 'user_text')
    if not literal:
        if re.search(r'\b([^\W\d_]+)(?:\s+\1){2,}\b', answer, re.I):
            issues.append('word_loop')
        if re.search(r'([^\W\d_]{2,6})\1{2,}', answer, re.I):
            issues.append('syllable_loop')
        formal = bool(re.search(r'(?i)\b(logik\w*|logic\w*|negac\w*|negat\w*|and|or|xor|not|tfu)\b|T\s*[/,]\s*F', question))
        if answer.strip().upper() in ('T', 'F', 'U') and not formal:
            issues.append('logic_label_outside_logic')
    return dict(ok=not issues, issues=list(dict.fromkeys(issues)))


def source_bound(app, data, session):
    if data.get('use_material') or data.get('files') or data.get('paths'):
        return True
    if data.get('use_material') is not False and any(
            r.get('kind') in ('document', 'pasted_text', 'conversation_text')
            for r in data.get('_understanding', {}).get('source_refs', [])):
        return True
    state = app.dialogue.state(session) or {}
    return bool(state.get('source_text') or state.get('text'))


def knowledge_gap(question, result):
    if result.get('status') not in ('needs_clarification', 'unsupported', 'unknown', 'not_supported'):
        return False
    # Missing tool arguments and unresolved meanings must be clarified locally.
    if result.get('missing') or result.get('self_validation_request') or result.get('memory_context_question'):
        return False
    intent = result.get('dialogue', {}).get('intent') or result.get('learned_request', {}).get('intent')
    if intent in ('unsupported', 'explain_topic', 'compose'):
        return True
    if intent in ('missing_evidence', 'source_question'):
        from tsi_teacher.evidence_gate import numbered_event
        interrogative = re.match(r'(?i)^\s*(gdzie|where|kiedy|when|kto|who)\b', question)
        role = {'gdzie':'location','where':'location','kiedy':'time','when':'time','kto':'actor','who':'actor'}
        if interrogative and numbered_event(question, role[interrogative[1].lower()])[0]:
            return True
    if intent in ('missing_evidence', 'definition', 'meaning_question', 'source_question'):
        return bool(re.search(
            r'(?i)\b(co to(?: jest)?|czym (?:jest|są)|co oznacza|wyjaśnij|wytłumacz|'
            r'what (?:is|are|does)|define|explain|who (?:invented|discovered|wrote)|'
            r'kto (?:wynalazł|odkrył|napisał))\b', question))
    return False


def safe_failure(language, context=False):
    en = language == 'en'
    answer = ('I could not produce a complete answer from the supplied material. Please indicate the relevant passage or the missing information.' if en else
              'Nie udało mi się utworzyć kompletnej odpowiedzi z podanego materiału. Wskaż odpowiedni fragment lub brakującą informację.') if context else (
              'I could not produce a complete answer or confirm it in the available sources. Please provide more context or a source.' if en else
              'Nie udało mi się utworzyć kompletnej odpowiedzi ani potwierdzić jej w dostępnych źródłach. Podaj dodatkowy kontekst lub źródło.')
    return dict(status='needs_clarification', answer=answer, answer_language=language)


def resolve(app, question, data, session, result):
    checked = quality(result, question)
    result['answer_quality'] = checked
    gap = knowledge_gap(question, result)
    # Source-backed teacher results already have their own bounded source chain.
    if checked['ok'] and (result.get('teacher_route') or not gap or source_bound(app, data, session)):
        return result
    original = dict(status=result.get('status'), quality=checked,
                    answer_sha256=hashlib.sha256(str(result.get('answer', '')).encode('utf-8', errors='replace')).hexdigest())
    cause = 'knowledge_gap' if gap and checked['ok'] else 'generation_failure'
    context = source_bound(app, data, session)
    attempted = bool(data.get('_answer_lookup_attempted'))
    if context or result.get('teacher_route') or attempted:
        fixed = safe_failure(data.get('response_language', 'pl'), context)
        action = 'clarify_source' if context else 'clarify_after_recovery'
    else:
        data['_answer_lookup_attempted'] = True
        try:
            fixed = app.teacher_lookup(question, data, session)
        except (OSError, ValueError, TimeoutError):
            fixed = safe_failure(data.get('response_language', 'pl'))
        if not isinstance(fixed, dict) or not quality(fixed, question)['ok']:
            fixed = safe_failure(data.get('response_language', 'pl'))
        action = 'lookup_missing_knowledge' if gap and checked['ok'] else 'recover_invalid_answer'
    fixed['answer_quality'] = quality(fixed, question)
    fixed['answer_resolution'] = dict(schema='tsi.answer-resolution/1', action=action,
                                     cause=cause,
                                     lookup_attempts=int(bool(data.get('_answer_lookup_attempted'))),
                                     stages=['assess', 'diagnose', action, 'reassess'],
                                     original=original)
    return fixed
