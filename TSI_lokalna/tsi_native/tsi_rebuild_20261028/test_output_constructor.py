import unittest
import torch
from .core import EOS
from .output_constructor import OutputConstructor


class ConstructorTests(unittest.TestCase):
    def test_order_is_instructed_independently_of_input_order(self):
        module=OutputConstructor()
        data={'co':'książkę','czynność':'czyta','kto':'Ola'}
        answer=module.sentence(data,['kto','czynność','co'])
        self.assertEqual(answer['text'],'Ola czyta książkę.')
        self.assertTrue(answer['all_steps_executed'])
        self.assertEqual(answer['termination'],'planned_stop')
        changed=module.sentence(data,['co','czynność','kto'],terminal='!')
        self.assertEqual(changed['text'],'książkę czyta Ola!')

    def test_all_bytes_and_whitespace_survive(self):
        text='  Zażółć gęślą jaźń.\nDruga linia = 2/7.\n'*120
        out=OutputConstructor().construct({'materiał':text},[{'field':'materiał'}])
        self.assertEqual(out['text'],text)
        self.assertEqual(out['output_bytes'],len(text.encode()))
        self.assertEqual(out['matrix_rows'],len(text.encode())+1)

    def test_instructions_can_build_a_multi_part_answer(self):
        steps=[{'literal':'Wynik: '},{'field':'wynik'},{'literal':'\nUzasadnienie: '},{'field':'powód'},{'literal':'.'}]
        out=OutputConstructor().construct({'powód':'podano dwa równe składniki','wynik':'8'},steps)
        self.assertEqual(out['text'],'Wynik: 8\nUzasadnienie: podano dwa równe składniki.')
        missing=OutputConstructor().construct({'wynik':'8'},steps)
        self.assertEqual(missing['status'],'needs_data')
        self.assertEqual(missing['missing_fields'],['powód'])
        self.assertEqual(missing['text'],'')

    def test_invalid_plan_cannot_stop_early_or_emit_controls(self):
        module=OutputConstructor();source=torch.tensor([101],dtype=torch.long)
        for matrix in ([[2,EOS],[0,0]],[[0,0],[2,EOS],[2,EOS]],[[0,3],[2,EOS]],[[1,0],[2,EOS]]):
            with self.assertRaises(ValueError):module(source,torch.tensor(matrix,dtype=torch.long))
        module.emission_rules[0,0]=0
        with self.assertRaises(RuntimeError):module.construct({'x':'a'},[{'field':'x'}])

    def test_no_silent_capacity_cutoff(self):
        with self.assertRaises(ValueError):OutputConstructor(max_bytes=4).sentence({'x':'abcde'},['x'])
        with self.assertRaises(ValueError):OutputConstructor().construct({'x':'a'},[{'guess':'x'}])


if __name__=='__main__':unittest.main()
