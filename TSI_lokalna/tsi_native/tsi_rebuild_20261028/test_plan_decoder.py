import unittest
import torch
from .core import TSIRebuilt,EOS
from .output_constructor import OutputConstructor
from .response_planner import ResponsePlanner
from .plan_decoder import prepare,pack,execute_matrix


def item(data):
    constructor=OutputConstructor();plan=ResponsePlanner().build(data)
    source,matrix=constructor.compile(data,plan['steps'])
    return prepare(source,matrix,target=constructor(source,matrix))


class NeuralPlanTests(unittest.TestCase):
    def setUp(self):
        torch.set_num_threads(2);torch.manual_seed(428)
        self.model=TSIRebuilt(width=32,heads=2,layers=1,timdr=True,position_copy=True,field_router=True,plan_decoder=True)
        self.rows=[item({'object':'list','predicate':'pisze','subject':'Ola'}),item({'predicate':'czyta','subject':'Jan'})]

    def test_gradients_reach_encoder_decoder_and_plan(self):
        source,prefix,target,positions,ops=pack(self.rows,'cpu')
        lp,att,gate=self.model.forward_plan(source,prefix,positions,ops,.3)
        loss=torch.nn.functional.nll_loss(lp.transpose(1,2),target,ignore_index=-100)
        loss.backward()
        for name in ('encoder','decoder','timdr','plan_operation','plan_input','plan_query','plan_gate'):
            total=sum(float(p.grad.abs().sum()) for n,p in self.model.named_parameters() if n.startswith(name+'.') and p.grad is not None)
            self.assertGreater(total,0,name)

    def test_cache_matches_and_reference_is_not_fed_to_model(self):
        cached=self.model.generate_plan(self.rows)
        self.assertEqual(cached,self.model.generate_plan(self.rows,use_cache=False))
        wrong=[{**r,'target':[EOS]*len(r['target'])} for r in self.rows]
        self.assertEqual(cached,self.model.generate_plan(wrong))

    def test_matrix_does_not_overwrite_wrong_neural_answer(self):
        with torch.no_grad():
            self.model.plan_gate.bias.fill_(-100)
            self.model.output.weight.zero_();self.model.output.bias.zero_();self.model.output.bias[EOS]=100
        answer=self.model.generate_plan(self.rows)[0]
        self.assertEqual(answer['text'],'')
        self.assertFalse(answer['plan_complete'])

    def test_copy_cursor_and_capacity_are_validated(self):
        constructor=OutputConstructor();src,matrix=constructor.compile({'x':'żółw'},[{'field':'x'}])
        with self.assertRaises(ValueError):prepare(src,matrix,max_context=3)
        invalid=matrix.clone();invalid[0,1]=999
        with self.assertRaises(ValueError):prepare(src,invalid)

    def test_raw_lane_uses_addressed_source_and_cache_agrees(self):
        model=TSIRebuilt(**{**self.model.config,'plan_raw_lane':True});model.load_state_dict(self.model.state_dict())
        outputs=model.generate_plan(self.rows,hint_strength=0.)
        self.assertEqual(outputs,model.generate_plan(self.rows,hint_strength=0.,use_cache=False))
        self.assertEqual(outputs[0]['text'],'Ola pisze list.')
        changed={**self.rows[0],'cursors':list(self.rows[0]['cursors'])}
        changed['cursors'][0]=changed['cursors'][1]
        self.assertNotEqual(model.generate_plan([changed],0.)[0]['text'],outputs[0]['text'])

    def test_long_neural_execution_preserves_utf8_across_windows(self):
        model=TSIRebuilt(**{**self.model.config,'plan_raw_lane':True});model.load_state_dict(self.model.state_dict())
        text='Zażółć gęślą jaźń.\n'*7
        constructor=OutputConstructor();source,matrix=constructor.compile({'x':text},[{'field':'x'}])
        result=execute_matrix(model,source,matrix,chunk_bytes=17)
        self.assertEqual(result['text'],text)
        self.assertTrue(result['utf8_valid']);self.assertTrue(result['plan_complete'])
        self.assertGreater(result['neural_windows'],1)


if __name__=='__main__':unittest.main()
