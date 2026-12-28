from pathlib import Path
import pytest
from language_rehearsal import data

def test_rehearsal_splits_do_not_share_examples():
 rows=data()
 for task in ['legacy','quantity']:
  ids={split:{r['id'] for r in rows if r['task']==task and r['split']==split} for split in ['train','validation','test']}
  assert all(ids.values())
  assert not ids['train']&ids['test']
  assert not ids['validation']&ids['test']
  assert not ids['train']&ids['validation']

def test_old_and_new_tasks_have_explicit_distinct_identity():
 rows=data()
 assert all(len(r['features'])==24 for r in rows)
 assert all(r['features'][:2]==([1,0] if r['task']=='legacy' else [0,1]) for r in rows)
 assert {r['text'].split()[0] for r in rows if r['task']=='legacy'}

def test_training_contains_all_vocabulary_used_for_testing():
 rows=data();training={w for r in rows if r['split']=='train' for w in r['text'].split()}
 assert {w for r in rows if r['split']=='test' for w in r['text'].split()}<=training
