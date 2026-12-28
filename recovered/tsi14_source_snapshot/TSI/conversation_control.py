"""Explicit conversation control before binding a pending tool argument.

Clears only active session state, preserving archived sources and other users.
"""
import re
from dialogue_service import fold

def route(app, text, data, session):
    raw = fold(text).strip()
    # Quoted material and questions about a word are not control commands.
    clauses = [part.strip() for part in re.split(r'[.!;]+', raw) if part.strip()]
    if not clauses:
        return None
    switch = re.compile(r'(?:zmienmy temat|zmien temat|przejdzmy do innego tematu|change (?:the )?(?:topic|subject)|let[’\x27]s change (?:the )?(?:topic|subject))')
    cancel = re.compile(r'(?:anuluj(?: zadanie| wykres)?|cancel(?: (?:the )?(?:task|plot))?|nie rysuj(?: wykresu)?|do not (?:draw|plot)(?: (?:a|the) (?:graph|plot))?)')
    changing = any(switch.fullmatch(part) for part in clauses)
    cancelling = any(cancel.fullmatch(part) for part in clauses)
    if not (changing or cancelling):
        return None
    if not all(switch.fullmatch(part) or cancel.fullmatch(part) for part in clauses):
        # "Nie rysuj. Oblicz 2+3" must still execute the explicit second act.
        return None
    keys = ['request_contract_v1', 'pending_tool_task_v1', 'numeric_problem_v1', 'numeric_active_v1', 'compound_motion_v1', 'gf_sentence_context_v1']
    if changing:
        keys += ['source_generator_v3', 'dialogue_v1', 'lexical_pending_v1', 'web_query_v1', 'working_conversation_v1']
    for key in keys:
        app.store.state(session, key, {})
    en = data.get('response_language') == 'en'
    return dict(status='conversation_topic_changed' if changing else 'cancelled',
        answer=('Topic changed. What would you like to discuss?' if en else 'Zmieniam temat. O czym chcesz porozmawiać?') if changing else
               ('The pending task has been cancelled.' if en else 'Anulowałem oczekujące zadanie.'),
        answer_language='en' if en else 'pl', answer_method='explicit_session_control',
        conversation_control=dict(changed_topic=changing, cancelled_pending=True, cleared_keys=keys,
                                  archived_sources_preserved=True))
