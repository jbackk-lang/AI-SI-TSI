"""Persistent, profile-scoped incubation of user evidence. Never trains weights."""
from contextlib import closing
from dataclasses import asdict, dataclass
from pathlib import Path
import hashlib
import json
import math
import re
import shutil
import sqlite3
import time
import uuid


@dataclass(frozen=True)
class BufferPolicy:
    initial_entries: int = 10000
    maximum_entries: int = 200000
    initial_text_bytes: int = 64 * 1024 * 1024
    maximum_text_bytes: int = 1024 * 1024 * 1024
    reserve_disk_bytes: int = 2 * 1024 * 1024 * 1024
    high_water: float = .8
    input_lookahead: int = 2048


class MemoryIncubator:
    def __init__(self, path, policy=None):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.policy = policy or BufferPolicy()
        p = self.policy
        if not (0 < p.initial_entries <= p.maximum_entries and
                0 < p.initial_text_bytes <= p.maximum_text_bytes and 0 < p.high_water < 1):
            raise ValueError('Invalid buffer policy')
        with closing(self.connect()) as db, db:
            db.execute('PRAGMA journal_mode=WAL')
            db.executescript('''
              CREATE TABLE IF NOT EXISTS incubator_profiles(
                profile TEXT PRIMARY KEY, soft_entries INTEGER, soft_bytes INTEGER,
                records INTEGER DEFAULT 0, text_bytes INTEGER DEFAULT 0,
                largest_input INTEGER DEFAULT 0, created REAL, enabled INTEGER DEFAULT 1);
              CREATE TABLE IF NOT EXISTS incubator_entries(
                id TEXT PRIMARY KEY, profile TEXT NOT NULL, fingerprint TEXT,
                source TEXT NOT NULL, kind TEXT NOT NULL, slot TEXT, value_hash TEXT,
                state TEXT NOT NULL, source_state TEXT NOT NULL, semantic_state TEXT NOT NULL,
                detail TEXT NOT NULL, tokens TEXT NOT NULL, created REAL, seen INTEGER DEFAULT 1,
                topic TEXT NOT NULL DEFAULT 'general',
                UNIQUE(profile,fingerprint));
              CREATE INDEX IF NOT EXISTS incubator_scope ON incubator_entries(profile,state,created);
              CREATE INDEX IF NOT EXISTS incubator_slots ON incubator_entries(profile,slot,state);
              CREATE VIRTUAL TABLE IF NOT EXISTS incubator_search USING fts5(
                id UNINDEXED, profile UNINDEXED, tokens, source,
                tokenize='unicode61 remove_diacritics 2');
              CREATE VIRTUAL TABLE IF NOT EXISTS incubator_vocabulary USING fts5vocab(incubator_search, 'row');
              CREATE TABLE IF NOT EXISTS incubator_events(
                seq INTEGER PRIMARY KEY, profile TEXT, action TEXT, before_rows TEXT,
                after_rows TEXT, reversible INTEGER DEFAULT 0, undone INTEGER DEFAULT 0, created REAL);
              CREATE TABLE IF NOT EXISTS incubator_topics(
                profile TEXT, topic TEXT, label TEXT, state TEXT DEFAULT 'ACTIVE',
                created REAL, accessed REAL, PRIMARY KEY(profile,topic));
              CREATE TABLE IF NOT EXISTS incubator_topic_entities(
                profile TEXT, entity TEXT, topic TEXT, PRIMARY KEY(profile,entity,topic));
            ''')
            profile_columns = {row[1] for row in db.execute('PRAGMA table_info(incubator_profiles)')}
            if 'enabled' not in profile_columns:
                db.execute('ALTER TABLE incubator_profiles ADD COLUMN enabled INTEGER DEFAULT 1')
            columns = {row[1] for row in db.execute('PRAGMA table_info(incubator_entries)')}
            if 'topic' not in columns:
                db.execute("ALTER TABLE incubator_entries ADD COLUMN topic TEXT NOT NULL DEFAULT 'general'")
            db.execute('CREATE INDEX IF NOT EXISTS incubator_topic_entries ON incubator_entries(profile,topic,state)')
            db.execute("INSERT OR IGNORE INTO incubator_topics(profile,topic,label,created,accessed) SELECT DISTINCT profile,'general','Ogólne',?,? FROM incubator_entries WHERE topic='general'", (time.time(), time.time()))

    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        return db

    @staticmethod
    def _profile(profile):
        if not isinstance(profile, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', profile):
            raise ValueError('Invalid memory profile')
        return profile

    def _ensure(self, db, profile):
        self._profile(profile)
        db.execute('INSERT OR IGNORE INTO incubator_profiles(profile,soft_entries,soft_bytes,created) VALUES(?,?,?,?)',
                   (profile, self.policy.initial_entries, self.policy.initial_text_bytes, time.time()))
        return dict(db.execute('SELECT * FROM incubator_profiles WHERE profile=?', (profile,)).fetchone())

    @staticmethod
    def _rounded_size(minimum, target, maximum):
        value = minimum
        while value < target and value < maximum:
            value = min(maximum, value * 2)
        return value

    def _capacity(self, db, profile, count, incoming_bytes, largest):
        current = self._ensure(db, profile)
        p = self.policy
        entries = current['records'] + count
        used = current['text_bytes'] + incoming_bytes
        # Quotas grow; SQLite allocates actual disk space only as evidence arrives.
        target_entries = math.ceil(entries / p.high_water)
        target_bytes = max(math.ceil(used / p.high_water), largest * p.input_lookahead)
        soft_entries = max(current['soft_entries'], self._rounded_size(p.initial_entries, target_entries, p.maximum_entries))
        soft_bytes = max(current['soft_bytes'], self._rounded_size(p.initial_text_bytes, target_bytes, p.maximum_text_bytes))
        free = shutil.disk_usage(self.path.parent).free
        disk_room = max(0, free - p.reserve_disk_bytes)
        estimated_disk_write = incoming_bytes * 4 + count * 8192
        if entries > p.maximum_entries or used > p.maximum_text_bytes or estimated_disk_write > disk_room:
            return False, current
        db.execute('UPDATE incubator_profiles SET soft_entries=?,soft_bytes=?,largest_input=max(largest_input,?) WHERE profile=?',
                   (soft_entries, soft_bytes, largest, profile))
        return True, current

    @staticmethod
    def _event(db, profile, action, before, after, reversible=False):
        db.execute('INSERT INTO incubator_events(profile,action,before_rows,after_rows,reversible,created) VALUES(?,?,?,?,?,?)',
                   (profile, action, json.dumps(before, ensure_ascii=False), json.dumps(after, ensure_ascii=False), int(reversible), time.time()))

    def observe(self, profile, source, entries, source_role='user'):
        if source_role != 'user':
            raise ValueError('Only user observations can enter memory')
        if not isinstance(source, str) or not source.strip() or len(source.encode('utf-8')) > 1024 * 1024:
            raise ValueError('Invalid memory source size')
        if not isinstance(entries, list) or not 1 <= len(entries) <= 64:
            raise ValueError('Provide 1–64 memory candidates')
        prepared = []
        for item in entries:
            if item.get('kind') not in ('fact', 'quote', 'pending'):
                raise ValueError('Invalid candidate kind')
            text = item.get('source', source)
            if not isinstance(text, str) or text not in source:
                raise ValueError('Candidate must quote its actual source')
            tokens = ' '.join(dict.fromkeys(str(v) for v in item.get('tokens', [])))
            fingerprint = hashlib.sha256(json.dumps([text, item.get('slot'), item.get('value')], ensure_ascii=False, sort_keys=True).encode()).hexdigest()
            prepared.append((item, text, tokens, fingerprint))
        observed = []
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            self._ensure(db, profile)
            new = [r for r in prepared if not db.execute('SELECT 1 FROM incubator_entries WHERE profile=? AND fingerprint=?', (profile, r[3])).fetchone()]
            needed = sum(len(r[1].encode('utf-8')) for r in new)
            allowed, _ = self._capacity(db, profile, len(new), needed, len(source.encode('utf-8')))
            if not allowed:
                return {'status': 'capacity_reached', 'entries': [], 'overwritten': False}
            for item, text, tokens, fingerprint in prepared:
                duplicate = db.execute('SELECT id FROM incubator_entries WHERE profile=? AND fingerprint=?', (profile, fingerprint)).fetchone()
                if duplicate:
                    db.execute('UPDATE incubator_entries SET seen=seen+1 WHERE id=?', (duplicate['id'],))
                    observed.append({'id': duplicate['id'], 'duplicate': True})
                    continue
                identifier = uuid.uuid4().hex
                kind = item['kind']
                topic = str(item.get('topic') or 'general')
                label = str(item.get('topic_label') or 'Ogólne')
                if len(topic) > 160 or len(label) > 160:
                    raise ValueError('Topic label is too long')
                db.execute('INSERT OR IGNORE INTO incubator_topics(profile,topic,label,created,accessed) VALUES(?,?,?,?,?)',
                           (profile, topic, label, time.time(), time.time()))
                for entity in list(dict.fromkeys(str(v) for v in item.get('entities', []) if v))[:8]:
                    db.execute('INSERT OR IGNORE INTO incubator_topic_entities VALUES(?,?,?)', (profile, entity[:160], topic))
                value_hash = hashlib.sha256(json.dumps(item.get('value'), sort_keys=True, ensure_ascii=False).encode()).hexdigest()
                state = 'PENDING' if kind == 'pending' else 'ACTIVE'
                conflicts = []
                slot = item.get('slot')
                if kind == 'fact' and slot:
                    conflicts = db.execute("SELECT id,state FROM incubator_entries WHERE profile=? AND slot=? AND value_hash!=? AND state IN ('ACTIVE','CONFLICT')", (profile, slot, value_hash)).fetchall()
                    if conflicts:
                        state = 'CONFLICT'
                        db.execute("UPDATE incubator_entries SET state='CONFLICT' WHERE profile=? AND slot=? AND state='ACTIVE'", (profile, slot))
                detail = json.dumps({k: v for k, v in item.items() if k not in ('tokens', 'source')}, ensure_ascii=False)
                db.execute('INSERT INTO incubator_entries(id,profile,fingerprint,source,kind,slot,value_hash,state,source_state,semantic_state,detail,tokens,created,seen,topic) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                           (identifier, profile, fingerprint, text, kind, slot, value_hash, state,
                            'T', 'T' if kind == 'fact' else 'U', detail, tokens, time.time(), 1, topic))
                db.execute('INSERT INTO incubator_search VALUES(?,?,?,?)', (identifier, profile, tokens, text))
                db.execute('UPDATE incubator_profiles SET records=records+1,text_bytes=text_bytes+? WHERE profile=?', (len(text.encode('utf-8')), profile))
                self._event(db, profile, 'incubate', [], [{'id': identifier, 'state': 'PENDING'}])
                self._event(db, profile, 'validate_and_consolidate', [], [{'id': identifier, 'state': state}])
                observed.append({'id': identifier, 'state': state, 'kind': kind, 'conflicts': len(conflicts)})
        return {'status': 'observed', 'entries': observed, 'overwritten': False}

    def retrieve(self, profile, tokens, limit=8, include_closed=False):
        self._profile(profile)
        terms = list(dict.fromkeys(str(v) for v in tokens if re.fullmatch(r'[^\W_]+', str(v), re.UNICODE)))[:40]
        if not terms:
            return []
        with closing(self.connect()) as db:
            frequencies = dict(db.execute('SELECT term,doc FROM incubator_vocabulary WHERE term IN (' + ','.join('?' for _ in terms) + ')', terms))
            present = [term for term in terms if term in frequencies]
            if not present:
                return []
            rarest = min(frequencies[term] for term in present)
            anchors = [term for term in present if frequencies[term] <= max(rarest * 8, rarest + 8)]
            def search(selected):
                match = ' OR '.join('"' + term + '"' for term in selected)
                closed_filter = '' if include_closed else " AND coalesce(t.state,'ACTIVE')!='CLOSED'"
                return db.execute('''SELECT e.*,t.label AS topic_label,t.state AS topic_state FROM incubator_search s JOIN incubator_entries e ON e.id=s.id
                LEFT JOIN incubator_topics t ON t.profile=e.profile AND t.topic=e.topic
                WHERE incubator_search MATCH ? AND e.profile=? AND e.state IN ('ACTIVE','CONFLICT')
                ''' + closed_filter + ' ORDER BY bm25(incubator_search) LIMIT ?', (match, profile, max(1, min(int(limit) * 4, 80)))).fetchall()
            rows = search(anchors)
            overlap = max((len(set(terms) & set(row['tokens'].split())) for row in rows), default=0)
            if overlap < min(2, len(present)) and set(anchors) != set(present):
                rows = search(present)
        result = []
        for row in rows:
            item = dict(row)
            item['overlap'] = len(set(terms) & set(item['tokens'].split()))
            item['detail'] = json.loads(item['detail'])
            result.append(item)
        return sorted(result, key=lambda r: (r['overlap'], r['created']), reverse=True)[:max(1, min(int(limit), 20))]

    def status(self, profile, limit=20, offset=0, topic=None):
        with closing(self.connect()) as db, db:
            p = self._ensure(db, profile)
            counts = dict(db.execute('SELECT state,count(*) FROM incubator_entries WHERE profile=? GROUP BY state', (profile,)).fetchall())
            query = "SELECT e.id,e.source,e.kind,e.state,e.source_state,e.semantic_state,e.created,e.seen,e.topic,t.label AS topic_label FROM incubator_entries e LEFT JOIN incubator_topics t ON t.profile=e.profile AND t.topic=e.topic WHERE e.profile=? AND e.state NOT IN ('ARCHIVED','REJECTED','SUPERSEDED')"
            params = [profile]
            if topic:
                query += ' AND e.topic=?'; params.append(topic)
            else:
                query += " AND coalesce(t.state,'ACTIVE')='ACTIVE'"
            query += ' ORDER BY e.created DESC LIMIT ? OFFSET ?'
            rows = db.execute(query, params + [max(1, min(100, int(limit))), max(0, int(offset))]).fetchall()
            topics = db.execute('''SELECT t.topic,t.label,t.state,count(e.id) AS records FROM incubator_topics t
              LEFT JOIN incubator_entries e ON e.profile=t.profile AND e.topic=t.topic
              WHERE t.profile=? GROUP BY t.topic HAVING count(e.id)>0 ORDER BY t.accessed DESC LIMIT 200''', (profile,)).fetchall()
        return {'enabled': bool(p['enabled']), 'counts': counts, 'records': [dict(row) for row in rows], 'topics': [dict(row) for row in topics], 'capacity': {
            'entries': p['soft_entries'], 'maximum_entries': self.policy.maximum_entries,
            'text_bytes': p['soft_bytes'], 'maximum_text_bytes': self.policy.maximum_text_bytes,
            'used_entries': p['records'], 'used_text_bytes': p['text_bytes'],
            'largest_input_bytes': p['largest_input'], 'adaptive': True, 'storage': 'disk',
            'database_bytes': self.path.stat().st_size if self.path.exists() else 0}}

    def is_enabled(self, profile):
        with closing(self.connect()) as db, db:
            return bool(self._ensure(db, profile)['enabled'])

    def set_enabled(self, profile, enabled):
        if type(enabled) is not bool:
            raise ValueError('Memory enabled must be a boolean')
        with closing(self.connect()) as db, db:
            self._ensure(db, profile)
            db.execute('UPDATE incubator_profiles SET enabled=? WHERE profile=?', (int(enabled), profile))
        return self.status(profile)

    def related_topics(self, profile, topic):
        self._profile(profile)
        with closing(self.connect()) as db:
            rows = db.execute('''SELECT DISTINCT t.topic,t.label,t.state FROM incubator_topic_entities a
              JOIN incubator_topic_entities b ON b.profile=a.profile AND b.entity=a.entity AND b.topic!=a.topic
              JOIN incubator_topics t ON t.profile=b.profile AND t.topic=b.topic
              WHERE a.profile=? AND a.topic=? LIMIT 16''', (profile, topic)).fetchall()
        return [dict(row) for row in rows]

    def decide(self, profile, identifier, action):
        if action not in ('approve', 'reject', 'forget'):
            raise ValueError('Unknown memory decision')
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            self._ensure(db, profile)
            row = db.execute('SELECT * FROM incubator_entries WHERE profile=? AND id=?', (profile, identifier)).fetchone()
            if not row:
                raise ValueError('Memory item does not belong to this profile')
            before = [{'id': identifier, 'state': row['state']}]
            if action == 'approve' and row['slot']:
                others = db.execute("SELECT id,state FROM incubator_entries WHERE profile=? AND slot=? AND id!=? AND state IN ('ACTIVE','CONFLICT')", (profile, row['slot'], identifier)).fetchall()
                before += [dict(v) for v in others]
                db.execute("UPDATE incubator_entries SET state='SUPERSEDED' WHERE profile=? AND slot=? AND id!=? AND state IN ('ACTIVE','CONFLICT')", (profile, row['slot'], identifier))
            state = {'approve': 'ACTIVE', 'reject': 'REJECTED', 'forget': 'ARCHIVED'}[action]
            db.execute('UPDATE incubator_entries SET state=? WHERE profile=? AND id=?', (state, profile, identifier))
            after = [dict(v) for v in db.execute('SELECT id,state FROM incubator_entries WHERE profile=? AND id IN (' + ','.join('?' for _ in before) + ')', [profile] + [v['id'] for v in before])]
            self._event(db, profile, action, before, after, reversible=True)
        return self.status(profile)

    def undo(self, profile, count=1):
        if type(count) is not int or not 1 <= count <= 2:
            raise ValueError('Undo one or two memory decisions')
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            self._ensure(db, profile)
            events = db.execute('SELECT * FROM incubator_events WHERE profile=? AND reversible=1 AND undone=0 ORDER BY seq DESC LIMIT ?', (profile, count)).fetchall()
            for event in events:
                after = json.loads(event['after_rows'])
                # New evidence must not be overwritten by undoing an obsolete decision.
                def current_state(item):
                    if item.get('kind') == 'topic':
                        row = db.execute('SELECT state FROM incubator_topics WHERE profile=? AND topic=?', (profile, item['id'])).fetchone()
                    else:
                        row = db.execute('SELECT state FROM incubator_entries WHERE profile=? AND id=?', (profile, item['id'])).fetchone()
                    return row['state'] if row else None
                if any(current_state(r) != r['state'] for r in after):
                    raise ValueError('Newer evidence changed this item; inspect it before undoing')
                for row in json.loads(event['before_rows']):
                    if row.get('kind') == 'topic':
                        db.execute('UPDATE incubator_topics SET state=? WHERE profile=? AND topic=?', (row['state'], profile, row['id']))
                    else:
                        db.execute('UPDATE incubator_entries SET state=? WHERE profile=? AND id=?', (row['state'], profile, row['id']))
                db.execute('UPDATE incubator_events SET undone=1 WHERE seq=?', (event['seq'],))
        return self.status(profile)

    def export(self, profile):
        self._profile(profile)
        with closing(self.connect()) as db:
            rows = db.execute('SELECT * FROM incubator_entries WHERE profile=? ORDER BY created', (profile,)).fetchall()
            topics = db.execute('SELECT * FROM incubator_topics WHERE profile=?', (profile,)).fetchall()
        return {'schema': 'tsi.memory-incubator/1', 'entries': [dict(row) for row in rows], 'topics': [dict(row) for row in topics]}

    def topic_state(self, profile, topic, action):
        if action not in ('sleep', 'wake', 'close'):
            raise ValueError('Unknown topic action')
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT state FROM incubator_topics WHERE profile=? AND topic=?', (self._profile(profile), topic)).fetchone()
            if not row:
                raise ValueError('Topic does not belong to this memory profile')
            state = {'sleep': 'ARCHIVED', 'wake': 'ACTIVE', 'close': 'CLOSED'}[action]
            db.execute('UPDATE incubator_topics SET state=? WHERE profile=? AND topic=?', (state, profile, topic))
            self._event(db, profile, 'topic_' + action, [{'kind': 'topic', 'id': topic, 'state': row['state']}],
                        [{'kind': 'topic', 'id': topic, 'state': state}], reversible=True)
        return self.status(profile)

    def clear(self, profile):
        self._profile(profile)
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('DELETE FROM incubator_search WHERE profile=?', (profile,))
            db.execute('DELETE FROM incubator_entries WHERE profile=?', (profile,))
            db.execute('DELETE FROM incubator_events WHERE profile=?', (profile,))
            db.execute('DELETE FROM incubator_profiles WHERE profile=?', (profile,))
            db.execute('DELETE FROM incubator_topics WHERE profile=?', (profile,))
            db.execute('DELETE FROM incubator_topic_entities WHERE profile=?', (profile,))
        return self.status(profile)
