from pathlib import Path
import random
import torch
from tsi_clean_core import CleanTSI
from tsi_clean_memory import VerifiedMemory

torch.set_num_threads(1)
model=CleanTSI(width=32,heads=4,encoder_layers=1,decoder_layers=1)
path=Path(__file__).resolve().parent/'data/tsi_clean_memory_test.sqlite'
bank=VerifiedMemory(path)
rows=[dict(id='train-'+v,text='LOGIC ternary BUF '+v,answer=v,kind='logic') for v in 'TFU']
bank.register_train(rows,model,'identity_test')
try:
    bank.register_train([dict(text='LOGIC ternary BUF T',answer='F')],model,'wrong_test')
    raise AssertionError('Invalid label entered verified memory')
except ValueError:pass
observation=dict(input='LOGIC  ternary  BUF  T',text='F',answer='T',correct=False)
bank.observe([observation],model,'memory-test',1,'dev')
bank.db.close();bank=VerifiedMemory(path)
replayed=bank.replay(model,random.Random(1),'identity_test')
assert {r['answer'] for r in replayed}==set('TFU')
assert all(r['text']!=observation['input'] for r in replayed)
assert bank.db.execute('SELECT COUNT(*) FROM lessons WHERE topic=?',('wrong_test',)).fetchone()[0]==0
assert bank.db.execute('SELECT chosen FROM observations WHERE run=?',('memory-test',)).fetchone()[0]=='F'
bank.register_train([dict(text='LOGIC binary NOT T',answer='F'),dict(text='LOGIC binary NOT F',answer='T')],model,'not_test')
import json
hashes=json.dumps(model.rules.hashes)
for topic in ('identity_test','not_test'):
    bank.db.execute('INSERT OR REPLACE INTO passed_stages VALUES (?,?,?,?,?)',('test-qualified-'+topic,0,topic,'test-only',hashes))
bank.db.commit()
for seed in range(8):
    replay=bank.replay_passed_by_topic(model,random.Random(seed))
    assert {(r['replay_topic'],r['answer']) for r in replay}=={('identity_test',v) for v in 'TFU'}|{('not_test',v) for v in 'TF'}
    assert all(r['text']!=observation['input'] for r in replay)
bank.db.close()
for text,result in [('T','T'),('id(U)','U'),('¬T','F'),('T ∧ F','F'),('T ∨ U','T'),('a ∈ {a,b}','T'),('c ∈ {a,b}','F'),('a ∈ ?','U'),('a ∈ ∅','F')]:
    assert model.answer(text)['text']==result,(text,model.answer(text))
print('PASS: persistent verified memory; wrong labels rejected; test errors stored without entering rehearsal; mathematical notation rules verified.')
