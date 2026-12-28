"""Names refer to typed concepts; morphology supplies candidates, not certainty.

The initial bank is one mathematics branch of the existing larger dictionary.
These methods retrieve evidence for the neural reader, never a task answer.
"""
import json
from pathlib import Path
import unicodedata


class SemanticAnchors:
    def __init__(self, path, word_memory=None, supplements=()):
        self.path = Path(path)
        self.records = json.loads(self.path.read_text(encoding='utf-8'))['records']
        for extra in supplements:
            self.records.extend(json.loads(Path(extra).read_text(encoding='utf-8'))['records'])
        if len({r['id'] for r in self.records}) != len(self.records):
            raise ValueError('Duplicate concept IDs')
        self.word_memory = word_memory

    def lookup(self, term, topic=None):
        if not isinstance(term, str) or not 1 <= len(term.strip()) <= 100:
            raise ValueError('Expected one bounded word, numeral or concept ID')
        term = unicodedata.normalize('NFC', term.strip()).casefold()
        candidates = []
        direct = []
        for record in self.records:
            if topic is not None and topic not in record['topic_path']:
                continue
            canonical = {record['id'].casefold(), record['name'].casefold()}
            if record['anchor'].get('arabic') is not None:
                canonical.add(record['anchor']['arabic'])
            aliases=record.get('aliases',[r['form'] for r in record.get('morphology',{}).get('forms',[])])
            forms = {unicodedata.normalize('NFC', f).casefold() for f in aliases}
            if term in canonical or term in forms:
                candidates.append(record)
                if term in canonical:
                    direct.append(record)
        result = dict(records=candidates, task_answer_generated=False)
        resolved = direct if direct else [r for r in candidates if topic==r['topic_path'][-1]]
        if resolved and len({r['denotes'] for r in resolved}) == 1 and topic is not None:
            record = resolved[0]
            missing = [field for field in ('denotes', 'anchor', 'topic_path') if not record.get(field)]
            return dict(result, status='needs_clarification' if missing else 'anchored', missing_fields=missing)
        if candidates:
            return dict(result, status='needs_clarification',
                        missing_fields=['topic'] if topic is None else ['semantic_group'])
        if self.word_memory is not None:
            result['dictionary_candidates'] = self.word_memory.lookup(term)['records']
        missing = ['selected_meaning', 'anchor'] if result.get('dictionary_candidates') else ['meaning', 'anchor']
        if topic is None:
            missing.append('topic')
        return dict(result, status='needs_clarification', missing_fields=missing)

    def group(self, topic):
        return [record for record in self.records if topic in record['topic_path']]

    def prepare(self, identifier, field):
        if field not in ('nazwa', 'zapis', 'grupa', 'temat','znaczenie','dzialanie','role'):
            raise ValueError('Unknown concept field')
        record = next((r for r in self.records if r['id'] == identifier or r['denotes']==identifier), None)
        if record is None or not record.get('anchor'):
            return dict(status='needs_clarification', missing_fields=['anchor'], task_answer_generated=False)
        compact = dict(temat=record['topic_path'][-2], grupa=record['topic_path'][-1],nazwa=record['name'])
        if record['anchor'].get('arabic') is not None:
            compact['zapis']=record['anchor']['arabic']
        if record.get('operator') is not None:
            compact['dzialanie']=record['operator']
        if field=='znaczenie':compact['znaczenie']=record['anchor']
        if field=='role' and record.get('argument_roles'):compact['role']=record['argument_roles']
        if field not in compact:
            return dict(status='needs_clarification',missing_fields=[field],task_answer_generated=False)
        return dict(status='ready', record_id=identifier, requested_field=field,
                    text='POJECIE '+json.dumps(compact, ensure_ascii=False, separators=(',', ':'))+
                         '\nPOLE '+field,
                    source_refs=record['word_memory'], task_answer_generated=False)
