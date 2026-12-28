import json
from pathlib import Path
import tempfile
import random
import unittest
from unittest.mock import patch
import torch
from .core import TSIRebuilt
from .snapshots import SnapshotQueue
from .train import dataset,pack


class RebuildTests(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory(prefix='queue-test-',dir=Path(__file__).parent)
        self.root=Path(self.folder.name)
    def tearDown(self):self.folder.cleanup()

    def test_retention_best_latest_and_foreign_files(self):
        q=SnapshotQueue(self.root/'queue',queue_len=3,log=lambda x:None)
        q.save(dict(step=0),0,is_best=True)
        foreign=q.root/'step-foreign';foreign.mkdir();(foreign/'keep.txt').write_text('keep')
        for step in range(1,7):q.save(dict(step=step),step)
        self.assertEqual(q.load('best')['step'],0)
        self.assertEqual(q.load('latest')['step'],6)
        owned=[p for p in q.root.iterdir() if (p/'snapshot.json').is_file()]
        self.assertEqual(len(owned),3)
        self.assertTrue((foreign/'keep.txt').exists())

    def test_locked_cleanup_and_failed_save_preserve_pointers(self):
        q=SnapshotQueue(self.root/'queue',queue_len=2,log=lambda x:None)
        q.save(dict(step=0),0,is_best=True);q.save(dict(step=1),1)
        original=Path.unlink
        def locked(path,*args,**kwargs):
            if path.name=='checkpoint.pt':raise PermissionError('simulated Windows lock')
            return original(path,*args,**kwargs)
        with patch.object(Path,'unlink',locked):
            result=q.save(dict(step=2),2)
        self.assertTrue(result['cleanup']['over_limit'])
        self.assertTrue(result['cleanup']['warnings'])
        self.assertEqual(q.load('latest')['step'],2)
        q.manage_snapshots();before=q.pointers()
        with patch('torch.save',side_effect=OSError('interrupted write')):
            with self.assertRaises(OSError):q.save(dict(step=3),3)
        self.assertEqual(q.pointers(),before)
        self.assertEqual(q.load('best')['step'],0)
        self.assertEqual(q.load('latest')['step'],2)

    def test_checksum_and_unowned_directory(self):
        q=SnapshotQueue(self.root/'queue',log=lambda x:None)
        q.save(dict(step=0),0)
        checkpoint=q.root/q.pointers()['latest']/'checkpoint.pt'
        with checkpoint.open('ab') as file:file.write(b'corrupt')
        with self.assertRaises(ValueError):q.load()
        foreign=self.root/'foreign';foreign.mkdir();(foreign/'keep').write_text('x')
        with self.assertRaises(ValueError):SnapshotQueue(foreign)
        self.assertTrue((foreign/'keep').exists())

    def test_optimizer_and_rng_resume_exactly(self):
        torch.manual_seed(11);rng=random.Random(14)
        model=torch.nn.Sequential(torch.nn.Linear(3,5),torch.nn.Dropout(.2),torch.nn.Linear(5,1))
        optimizer=torch.optim.AdamW(model.parameters(),lr=.001)
        def update(net,opt):
            values=torch.tensor([[rng.random(),rng.random(),rng.random()]])
            opt.zero_grad();net(values).square().sum().backward();opt.step()
        update(model,optimizer)
        q=SnapshotQueue(self.root/'queue',log=lambda x:None)
        q.save(dict(weights=model.state_dict(),optimizer=optimizer.state_dict(),
            python_rng=rng.getstate(),torch_rng=torch.get_rng_state()),1)
        update(model,optimizer)
        expected={k:v.clone() for k,v in model.state_dict().items()}
        restored=torch.nn.Sequential(torch.nn.Linear(3,5),torch.nn.Dropout(.2),torch.nn.Linear(5,1))
        other=torch.optim.AdamW(restored.parameters(),lr=.001)
        saved=q.load();restored.load_state_dict(saved['weights']);other.load_state_dict(saved['optimizer'])
        rng.setstate(saved['python_rng']);torch.set_rng_state(saved['torch_rng'])
        update(restored,other)
        self.assertTrue(all(torch.equal(expected[k],v) for k,v in restored.state_dict().items()))

    def test_model_distribution_gradients_and_dataset(self):
        torch.set_num_threads(2);torch.manual_seed(8)
        model=TSIRebuilt(width=32,heads=4,layers=1,timdr=True)
        source,prefix,target,positions=pack(['kot','łódź'],torch.device('cpu'))
        logp,attention,gate=model(source,prefix)
        self.assertTrue(torch.allclose(logp.exp().sum(-1),torch.ones_like(gate.squeeze(-1)),atol=1e-6))
        loss=torch.nn.functional.nll_loss(logp.transpose(1,2),target,ignore_index=-100)
        loss.backward()
        for group in ('encoder','decoder','timdr','copy_key','copy_query','copy_gate'):
            gradients=[p.grad for n,p in model.named_parameters() if n.startswith(group+'.') and p.grad is not None]
            self.assertTrue(gradients,group)
            self.assertTrue(all(torch.isfinite(g).all() for g in gradients),group)
            self.assertGreater(sum(float(g.norm()) for g in gradients),0,group)
        data=dataset()
        self.assertFalse(set(data['train'])&set(data['test']))
        self.assertFalse(set(data['validation'])&set(data['test']))

    def test_field_routing_and_raw_assessment(self):
        from .fields import example,pack as pack_fields,KEYS
        from .train_fields import assess
        values=dict(slowo='łódź',typ='pojazd')
        rows=[example(values,key,order) for key in KEYS for order in (KEYS,KEYS[::-1])]
        model=TSIRebuilt(width=32,layers=1,position_copy=True,bounded_copy=True,field_router=True)
        source,prefix,target,positions=pack_fields(rows,torch.device('cpu'))
        logits,attention,_=model(source,prefix,task='field')
        torch.nn.functional.nll_loss(logits.transpose(1,2),target,ignore_index=-100).backward()
        for name,param in model.named_parameters():
            if name.startswith(('field_query','field_key')):
                self.assertTrue(torch.isfinite(param.grad).all())
                self.assertGreater(float(param.grad.norm()),0)
        self.assertTrue(torch.allclose(attention.sum(-1),torch.ones_like(attention.sum(-1)),atol=1e-6))
        for i in range(len(rows)):
            for j in range(target.shape[1]):
                if positions[i,j]>=0:self.assertEqual(int(source[i,positions[i,j]]),int(target[i,j]))
        report=assess(model,rows)
        self.assertEqual(report['total'],4)
        self.assertEqual(report['outputs'][0]['input'],rows[0]['text'])

    def test_dictionary_adapter_keeps_model_answer_and_rejects_ambiguous_format(self):
        from .dictionary_read import read_record,record_input
        class Dummy:
            config=dict(max_context=96)
            def generate(self,text,budget,task):
                return dict(text='odpowiedź modelu',termination='model_eos')
        response=read_record(Dummy(),dict(slowo='kot',typ='rzeczownik'),'typ')
        self.assertEqual(response['text'],'odpowiedź modelu')
        self.assertTrue(response['neural_generation_used'])
        with self.assertRaises(ValueError):record_input(dict(slowo='kot;typ=x',typ='rzeczownik'),'typ')
        with self.assertRaises(ValueError):record_input(dict(slowo='kot',typ='rzeczownik'),'opis')

    def test_remedial_curriculum_balances_questions_and_utf8_targets(self):
        from .fields import remedial_rows,KEYS
        rows=remedial_rows(random.Random(18),{'kot','czasownik'})
        self.assertEqual(len(rows),12)
        self.assertEqual([sum(r['requested']==k for r in rows) for k in KEYS],[6,6])
        self.assertTrue(any(len(r['answer'].encode())>=16 for r in rows))
        for row in rows:
            start=row['start']-1;size=len(row['answer'].encode())
            self.assertEqual(row['text'].encode()[start:start+size].decode(),row['answer'])
            self.assertFalse(set(row['values'].values())&{'kot','czasownik'})

    def test_meaning_records_are_disjoint_and_spans_exact(self):
        from .prepare_meanings import make_example
        data=json.loads((Path(__file__).parent/'meaning_records.json').read_text(encoding='utf-8'))
        groups={key:{r['word'].casefold() for r in data[key]} for key in ('train','validation','test')}
        self.assertFalse(groups['train']&(groups['validation']|groups['test']))
        self.assertFalse(groups['validation']&groups['test'])
        for record in data['train']+data['validation']+data['test']:
            for key in ('slowo','znaczenie'):
                for reverse in (False,True):
                    row=make_example(record,key,reverse)
                    self.assertLess(len(row['text'].encode())+2,96)
                    start=row['start']-1;size=len(row['answer'].encode())
                    self.assertEqual(row['text'].encode()[start:start+size].decode(),row['answer'])

    def test_retention_anchor_keeps_teacher_frozen(self):
        from .retention import token_anchor
        teacher=torch.randn(2,3,7,requires_grad=True)
        student=(teacher.detach()+torch.randn_like(teacher)*.4).requires_grad_()
        mask=torch.tensor([[True,True,False],[True,False,False]])
        loss=token_anchor(student,teacher,mask);loss.backward()
        self.assertIsNone(teacher.grad)
        self.assertGreater(float(student.grad.norm()),0)
        self.assertTrue(torch.isfinite(student.grad).all())
        self.assertLess(float(token_anchor(teacher.detach(),teacher.detach(),mask)),1e-5)


if __name__=='__main__':unittest.main()
