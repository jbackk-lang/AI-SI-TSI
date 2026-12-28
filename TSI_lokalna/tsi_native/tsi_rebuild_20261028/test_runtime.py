import json
from pathlib import Path
import unittest
import torch
from torch import nn
from .core import EOS,encode
from .runtime import TSIRuntime


class ReaderSpy(nn.Module):
    def __init__(self):super().__init__();self.calls=[]
    def generate(self,text,**kwargs):self.calls.append((text,kwargs));return dict(text='reader result',termination='model_eos')


class RuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(2);cls.reader=ReaderSpy();cls.runtime=TSIRuntime(cls.reader)

    def test_all_reference_tables_reach_protected_module(self):
        path=Path(__file__).parent.parent/'data/logic_rules.json';rules=json.loads(path.read_text(encoding='utf-8'))
        before=len(self.reader.calls)
        for mode,record in rules['modes'].items():
            for operator,table in record['tables'].items():
                for arguments,expected in table.items():
                    values=arguments.split();expression='NOT '+values[0] if operator=='NOT' else f'{values[0]} {operator} {values[1]}'
                    answer=self.runtime.answer(f'LOGIC {mode} {expression}')
                    self.assertEqual(answer['text'],expected)
                    self.assertTrue(answer['logic_sensor']['module_called'])
                    self.assertFalse(answer['raw_reader_generation_used'])
        self.assertEqual(before,len(self.reader.calls))

    def test_ordinary_words_are_not_truth_values(self):
        for text in ('tak','nie','nie wiem'):
            out=self.runtime.answer(text)
            self.assertFalse(out['logic_used']);self.assertEqual(out['status'],'needs_instruction');self.assertFalse(out['copy_fallback_used'])

    def test_mode_syntax_and_frozen_parameters(self):
        for text in ('LOGIC binary NOT U','LOGIC ternary T AND','LOGIC ternary NOT T extra'):
            with self.assertRaises(ValueError):self.runtime.answer(text)
        self.assertTrue(self.runtime.logic.verify())
        self.assertTrue(all(not p.requires_grad for p in self.runtime.logic.parameters()))
        self.assertEqual(self.runtime.answer('LOGIC ternary NOT (T OR U)')['text'],'F')

    def test_exact_prior_lesson_protocol(self):
        old=json.loads((Path(__file__).parent.parent/'tsi-character-position-20261028-short1/assessment.json').read_text(encoding='utf-8'))
        for row in old['logic_outputs']:
            self.assertEqual(self.runtime.answer(row['input'])['text'],row['expected'],row['input'])

    def test_instructed_output_reaches_constructor_without_raw_generation(self):
        before=len(self.reader.calls)
        result=self.runtime.answer(json.dumps({'data':{'co':'most','kto':'TSI','robi':'opisuje'},'order':['kto','robi','co']}),task='compose')
        self.assertEqual(result['text'],'TSI opisuje most.')
        self.assertEqual(len(self.reader.calls),before)
        self.assertFalse(result['raw_reader_generation_used'])

    def test_dynamic_plan_is_connected_to_common_entry(self):
        before=len(self.reader.calls)
        result=self.runtime.answer(json.dumps({'data':{'object':'most','predicate':'opisuje','subject':'TSI'},'terminal':'!'}),task='compose')
        self.assertEqual(result['text'],'TSI opisuje most!')
        self.assertTrue(result['plan_frozen_during_output'])
        self.assertEqual(result['planning'],'dynamic_role_matrix')
        self.assertEqual(len(self.reader.calls),before)

    def test_wrong_neural_result_is_not_replaced_by_matrix_result(self):
        class WrongReader(nn.Module):
            config={'plan_decoder':True,'max_context':96}
            def generate_plan(self,items,hint):
                self.seen_items=items
                return [dict(text='błąd',token_ids=encode('błąd')+[EOS],plan_complete=False,utf8_valid=True)]
        reader=WrongReader();runtime=TSIRuntime(reader,self.runtime.logic)
        out=runtime.respond({'subject':'Ola','predicate':'czyta'})
        self.assertEqual(out['text'],'błąd')
        self.assertEqual(out['status'],'execution_error')
        self.assertFalse(out['plan_match'])
        self.assertNotIn('target',reader.seen_items[0])

    def test_lemma_entry_derives_features_before_construction(self):
        request={'data':{'subject':'Ola','predicate':'czytać','object':'książka'},'negative':True}
        out=self.runtime.answer(json.dumps(request),task='compose_lemmas')
        self.assertEqual(out['text'],'Ola nie czyta książki.')
        self.assertTrue(out['automatic_agreement'])
        self.assertEqual(out['object_case'],'gen')


if __name__=='__main__':unittest.main()
