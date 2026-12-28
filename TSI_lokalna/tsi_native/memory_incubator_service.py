"""Incubate user assertions and recall attributed evidence in the existing panel."""
import hashlib
import json
import re
import sqlite3
import time
import unicodedata
from contextlib import closing
from memory_incubator import BufferPolicy, MemoryIncubator


def fold(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text.casefold().replace('ł', 'l')) if not unicodedata.combining(c))


STOP = set('a i w na z ze do o od po pod nad jest sa to ten ta te sie oraz lub nie jak co ale dla przy przez ma mam mnie prosze moj twoj nasz czy jaki ktory gdzie kiedy ile byc miec'.split())
QUESTION = re.compile(r'^(?:kto|co|gdzie|kiedy|jak|jaki|jaka|jakie|ktory|ktora|ktore|czy|ile|what|where|when|who|how)\b')
PROTECTED_STATUSES = ('dictionary', 'definition', 'knowledge', 'source_', 'document', 'calculated', 'computed')


class MemoryIncubatorService:
    def __init__(self, app, path=None):
        self.app = app
        config = app.config.get('memory_incubator', {})
        self.enabled = config.get('enabled', True)
        allowed = BufferPolicy.__dataclass_fields__
        policy = BufferPolicy(**{k: v for k, v in config.get('buffer', {}).items() if k in allowed})
        self.memory = MemoryIncubator(path or app.root / 'runtime/memory_incubator.sqlite', policy)

    def retire_context_source(self, session, state):
        identifier = state.get('source_context_id')
        if identifier:
            with closing(self.app.store.connect()) as db, db:
                db.execute("UPDATE context_evidence SET active=0 WHERE session=? AND id=? AND kind='conversation_text'", (session, identifier))

    def terms(self, text):
        words = re.findall(r'[^\W\d_]+', text, re.UNICODE)
        lemmas = set()
        morph = self.app.language.morphology()
        for word in words[:1200]:
            analyses = morph.lookup(word)
            content = [r for r in analyses if r.get('kind') in ('subst', 'depr', 'ger', 'adj', 'fin', 'praet', 'inf')]
            if content:
                lemmas.update(fold(r['lemma']) for r in content)
            elif len(word) > 2:
                lemmas.add(fold(word))
        return sorted(v for v in lemmas if v not in STOP and len(v) > 1)

    def candidates(self, text):
        if '?' in text or QUESTION.match(fold(text.strip())):
            return []
        analysis = self.app.dialogue.meaning.analyze(text)
        frames = analysis.get('frames', [])
        if analysis.get('complete') and frames and all(
                not f.get('question_slot') and f.get('modal', 'actual') == 'actual' and
                f.get('actor') and f.get('action') for f in frames):
            entries = []
            for frame in frames:
                source = frame.get('source', text)
                if source not in text:
                    continue
                # Modifiers, location and recipient are values, not part of the
                # entity/predicate identity: a change must be checked as a conflict.
                slot_fields = {k: frame.get(k, '') for k in ('actor', 'action', 'object', 'time', 'tense', 'condition')}
                slot = hashlib.sha256(json.dumps(slot_fields, sort_keys=True).encode()).hexdigest()
                value = {k: frame.get(k) for k in ('recipient', 'location', 'negated', 'role_modifiers')}
                label = ' · '.join(v for v in (frame.get('actor'), frame.get('object')) if v) or 'Ogólne'
                topic = hashlib.sha256(label.encode()).hexdigest()[:24]
                entries.append(dict(kind='fact', source=source, slot=slot, value=value,
                                    topic=topic, topic_label=label, entities=[frame.get('actor'), frame.get('object')],
                                    tokens=self.terms(source), validation='consistent_user_assertion'))
            return entries
        # An exact user quotation can be preserved even when its semantic parse
        # is unresolved. It is returned as a quotation, never as a verified world fact.
        morph = self.app.language.morphology()
        analyses = [r for word in re.findall(r'[^\W\d_]+', text, re.UNICODE)[:1200] for r in morph.lookup(word)]
        finite = any(r.get('kind') in ('fin', 'praet', 'bedzie') for r in analyses)
        first = re.findall(r'[^\W\d_]+', text, re.UNICODE)[:1]
        initial = morph.lookup(first[0]) if first else []
        imperative = any(r.get('kind') == 'impt' for r in initial) and not any(r.get('kind') in ('subst', 'depr') for r in initial)
        if finite and not imperative and len(self.terms(text)) >= 2:
            nouns = list(dict.fromkeys(r['lemma'] for r in analyses if r.get('kind') in ('subst', 'depr') and fold(r['lemma']) not in STOP))
            label = nouns[0] if nouns else 'Ogólne'
            topic = hashlib.sha256(label.encode()).hexdigest()[:24]
            return [dict(kind='quote', source=text, tokens=self.terms(text), semantic_parse='unresolved',
                         topic=topic, topic_label=label, entities=nouns[:8],
                         validation='exact_user_source_only')]
        return []

    @staticmethod
    def protected_result(result):
        return bool(result.get('execution_record') or result.get('time_result') or
                    result.get('workflow') or result.get('sources') or result.get('material_sources') or
                    str(result.get('status', '')).startswith(PROTECTED_STATUSES))

    def recall_before_external_lookup(self, text, data, session, profile):
        if data.get('mode', 'auto') != 'auto' or data.get('use_material') is True:
            return None
        if not ('?' in text or QUESTION.match(fold(text.strip()))) or re.search(r'\d', text):
            return None
        probe = self.apply(text, data, session, profile, {'status': 'memory_probe', 'answer': ''})
        data['_incubator_probe_done'] = True
        data['_incubator_probe_info'] = probe.get('memory_incubator', {})
        return probe if probe.get('status') in ('memory_recall', 'needs_clarification') else None

    def apply(self, text, data, session, profile, result):
        if result.get('memory_incubator') is not None:
            return result
        if data.get('_incubator_probe_done') and result.get('status') != 'memory_probe':
            result['memory_incubator'] = data.get('_incubator_probe_info', {})
            return result
        if not self.enabled or data.get('mode', 'auto') != 'auto' or data.get('use_material') is True:
            return result
        started = time.perf_counter()
        language = data.get('response_language', 'pl')
        en = language == 'en'
        question = '?' in text or bool(QUESTION.match(fold(text.strip())))
        outcome = {'status': 'no_observation', 'entries': []}
        try:
            if not self.memory.is_enabled(profile):
                result['memory_incubator'] = dict(status='paused', weights_changed=False)
                return result
            if not question:
                entries = [] if self.protected_result(result) else self.candidates(text)
                if entries:
                    for entry in entries:
                        entry['provenance'] = dict(speaker='user', session=session,
                                                   message_sha256=hashlib.sha256(text.encode()).hexdigest())
                    outcome = self.memory.observe(profile, text, entries)
                    fallback = result.get('status') == 'needs_clarification' or result.get('dialogue', {}).get('intent') in ('unsupported', 'missing_evidence')
                    if fallback and outcome['status'] == 'observed' and any(r.get('kind') == 'fact' for r in outcome['entries']):
                        states = {r.get('state') for r in outcome['entries']}
                        if 'CONFLICT' in states:
                            result = dict(status='needs_clarification', answer='There are conflicting versions in memory. Choose the current version in the memory panel.' if en else 'W pamięci są różne wersje tej informacji. Wybierz obowiązującą wersję w inkubatorze.', answer_language=language)
                        else:
                            result = dict(status='memory_observed', answer=('Saved in memory: ' if en else 'Zapisano w pamięci: ') + '„' + text + '”', answer_language=language)
            elif not self.protected_result(result):
                # Explicit material in the current conversation takes precedence.
                state = self.app.dialogue.state(session) or {}
                if not (state.get('source_text') or state.get('text')) or result.get('status') == 'needs_clarification':
                    matches = self.memory.retrieve(profile, self.terms(text))
                    if not any(r['overlap'] >= 2 for r in matches):
                        closed = [r for r in self.memory.retrieve(profile, self.terms(text), include_closed=True) if r['topic_state'] == 'CLOSED' and r['overlap'] >= 2]
                        if closed:
                            choices = list({r['topic']: dict(id=r['topic'], label=r['topic_label']) for r in closed}.values())
                            result = dict(status='needs_clarification', answer=('This topic was closed. Choose it in the incubator if you want to return to it.' if en else 'Ten temat został zamknięty. Jeśli chcesz do niego wrócić, wybierz go w inkubatorze.'), answer_language=language,
                                          memory_context_question=dict(missing=['reopen_topic'], choices=choices))
                    supported = [r for r in matches if r['state'] == 'ACTIVE' and r['semantic_state'] == 'T']
                    semantic = self.app.dialogue.meaning.answer(' '.join(r['source'] for r in supported), text) if supported and not any(r['state'] == 'CONFLICT' for r in matches) else None
                    if semantic and semantic.get('state') == 'supported' and semantic.get('query'):
                        result = dict(status='memory_recall', answer=semantic['answer'], answer_language=language,
                                      memory_evidence=[dict(id=r['id'], source=r['source'], kind=r['kind']) for r in supported],
                                      answer_method='memory_relational_matrix', memory_semantic_check=semantic['state'])
                        matches = []
                    else:
                        matches = [r for r in matches if r['overlap'] >= 2]
                    if matches:
                        best = matches[0]['overlap']
                        selected = [r for r in matches if r['overlap'] == best][:3]
                        topics = {r['topic'] for r in selected}
                        if any(r['state'] == 'CONFLICT' for r in selected):
                            result = dict(status='needs_clarification', answer=('Memory contains conflicting versions. Choose the current one in the incubator.' if en else 'W pamięci są sprzeczne wersje. Wybierz obowiązującą w inkubatorze.'), answer_language=language,
                                          memory_conflicts=[r['id'] for r in selected])
                        elif len(topics) > 1:
                            focus = self.app.store.state(session, 'incubator_context_v1') or {}
                            focused = [r for r in selected if r['topic'] == focus.get('topic')]
                            if focused:
                                selected = focused
                                quotations = list(dict.fromkeys(r['source'] for r in selected))
                                result = dict(status='memory_recall', answer='\n'.join('„' + s + '”' for s in quotations), answer_language=language,
                                              memory_evidence=[dict(id=r['id'], source=r['source'], kind=r['kind']) for r in selected],
                                              answer_method='focused_user_source_quotation')
                            else:
                                choices = [dict(id=r['topic'], label=r['topic_label']) for r in selected]
                                result = dict(status='needs_clarification', answer=('Specify what we are developing and which earlier information you mean: ' if en else 'Doprecyzuj, co rozwijamy i do której wcześniejszej informacji się odnosisz: ') + ', '.join(dict.fromkeys(r['topic_label'] for r in selected)), answer_language=language,
                                              memory_topics=choices, memory_context_question=dict(missing=['topic','reference'], choices=choices))
                        else:
                            quotations = list(dict.fromkeys(r['source'] for r in selected))
                            result = dict(status='memory_recall', answer='\n'.join('„' + s + '”' for s in quotations),
                                          answer_language=language, memory_evidence=[{
                                              'id': r['id'], 'source': r['source'], 'kind': r['kind'],
                                              'source_state': r['source_state'], 'semantic_state': r['semantic_state']}
                                              for r in selected],
                                          dialogue={'intent': 'memory_evidence', 'method': 'incubator_source_retrieval'},
                                          answer_method='attributed_user_source_quotation')
            result['memory_incubator'] = dict(outcome, elapsed_ms=round((time.perf_counter() - started) * 1000, 3),
                                             weights_changed=False, profile_scoped=True)
            return result
        except (OSError, ValueError, sqlite3.Error) as error:
            result['memory_incubator'] = dict(status='not_saved', message=str(error), weights_changed=False)
            return result

    def manage(self, profile, data, session=None):
        action = data.get('action', 'status')
        if action == 'status':
            result = self.memory.status(profile, offset=data.get('offset', 0), topic=data.get('topic'))
            if data.get('topic'):
                result['related_topics'] = self.memory.related_topics(profile, data['topic'])
            return result
        if action == 'enabled':
            return self.memory.set_enabled(profile, data.get('enabled'))
        if action in ('sleep', 'wake', 'close'):
            result = self.memory.topic_state(profile, data.get('topic'), action)
            if action in ('sleep', 'close') and session:
                context = self.app.store.state(session, 'incubator_context_v1') or {}
                if context.get('topic') == data.get('topic'):
                    self.app.store.state(session, 'incubator_context_v1', {})
                    active = self.app.dialogue.state(session) or {}
                    if active.get('memory_topic_id') == data.get('topic'):
                        self.retire_context_source(session, active)
                        self.app.dialogue.state(session, {})
            return result
        if action == 'focus':
            if not session:
                raise ValueError('Brak bieżącej rozmowy.')
            state = self.memory.status(profile, limit=10, topic=data.get('topic'))
            topic = next((r for r in state['topics'] if r['topic'] == data.get('topic')), None)
            if topic is None:
                raise ValueError('Nie znaleziono tematu w tej pamięci.')
            rows = [r for r in state['records'] if r['state'] == 'ACTIVE']
            if not rows:
                raise ValueError('Najpierw rozstrzygnij konflikt lub zatwierdź informację.')
            sources = []; characters = 0
            for row in rows:
                if row['source'] not in sources and characters + len(row['source']) <= 8000:
                    sources.append(row['source']); characters += len(row['source'])
            if not sources:
                raise ValueError('Temat jest obszerny. Wybierz konkretną informację.')
            self.memory.topic_state(profile, topic['topic'], 'wake')
            self.retire_context_source(session, self.app.dialogue.state(session) or {})
            self.app.store.state(session, 'incubator_context_v1', dict(topic=topic['topic'], label=topic['label']))
            text = '\n'.join(sources)
            self.app.dialogue.save(session, dict(intent='context', text=text, source_text=text, memory_topic_id=topic['topic'], missing=[]), 'Wybrano kontekst: ' + topic['label'])
            result = self.memory.status(profile, topic=topic['topic'])
            result['focused_topic'] = topic
            return result
        if action in ('approve', 'reject', 'forget'):
            return self.memory.decide(profile, data.get('id'), action)
        if action == 'undo':
            return self.memory.undo(profile, data.get('count', 1))
        if action == 'export':
            return self.memory.export(profile)
        if action == 'clear':
            if data.get('confirmed') is not True:
                raise ValueError('Potwierdź wyczyszczenie pamięci.')
            return self.memory.clear(profile)
        raise ValueError('Nieznane działanie inkubatora.')
