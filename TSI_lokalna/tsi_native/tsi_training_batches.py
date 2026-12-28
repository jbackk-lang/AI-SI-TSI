"""Resumeable balanced lesson sampling; RNG belongs to the training checkpoint."""
import hashlib
import json


class TeacherEpochSampler:
    """Visit every example in each task before reshuffling that task's deck."""
    def __init__(self, rows, rng, state=None):
        self.rows, self.rng = rows, rng
        self.fingerprint = hashlib.sha256(json.dumps(rows, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        self.groups = {task: [i for i, row in enumerate(rows) if row['task'] == task]
                       for task in ('lemma', 'operator')}
        self.decks = {task: [] for task in self.groups}
        self.completed = {task: 0 for task in self.groups}
        self.seen = {task: 0 for task in self.groups}
        if state:
            if state['fingerprint'] != self.fingerprint:
                raise ValueError('Lesson material changed; cannot reuse an old sampling deck')
            self.decks = state['decks']
            self.completed = state['completed']
            self.seen = state['seen']
            for task, deck in self.decks.items():
                if len(set(deck)) != len(deck) or not set(deck) <= set(self.groups[task]):
                    raise ValueError('Invalid saved lesson deck')

    def batch(self, language_count=4, math_count=2):
        selected = []
        for task, count in (('lemma', language_count), ('operator', math_count)):
            if len(self.groups[task]) < count:
                raise ValueError('Insufficient examples for lesson batch')
            for _ in range(count):
                if not self.decks[task]:
                    self.decks[task] = self.groups[task].copy()
                    self.rng.shuffle(self.decks[task])
                selected.append(self.rows[self.decks[task].pop()])
                self.seen[task] += 1
                if not self.decks[task]:
                    self.completed[task] += 1
        self.rng.shuffle(selected)
        return selected

    def state_dict(self):
        return dict(fingerprint=self.fingerprint, decks={k: v.copy() for k, v in self.decks.items()},
                    completed=self.completed.copy(), seen=self.seen.copy())

def sample_teacher_rows(rows,rng,language_count=4,math_count=2):
    language=[r for r in rows if r['task']=='lemma']
    math=[r for r in rows if r['task']=='operator']
    if len(language)<language_count or len(math)<math_count:
        raise ValueError('Insufficient examples for a balanced lesson batch')
    result=rng.sample(language,language_count)+rng.sample(math,math_count)
    rng.shuffle(result)
    return result
