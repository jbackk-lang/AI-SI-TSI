"""Logic first, generated association second, verified response last.

The control state describes verification coverage, not the truth of an
arbitrary sentence. Unsupported language stays U and cannot authorize a draft.
"""
from mandatory_logic_runtime import LogicGroundedEvidenceRuntime
from conversation_logic_verifier import ConversationLogicVerifier


class LogicFirstEvidenceRuntime(LogicGroundedEvidenceRuntime):
    def __init__(self,generator,tokenizer,logic=None):
        super().__init__(generator,tokenizer,logic)
        self.verifier=ConversationLogicVerifier(self.logic)
        from mandatory_set_runtime import MandatorySets
        self.sets=MandatorySets(self.logic)

    def _generate(self,context,question):
        from evidence_generator import answer_source
        return answer_source(self.generator,self.tokenizer,context,question)

    def _withhold(self,question,reason,check,draft=None):
        # This is an explicit control decision, not generated factual content.
        coverage='F' if check.get('state')=='F' else 'U'
        decision=self.logic.solve('T AND '+coverage)
        return dict(status='needs_clarification',text='Nie mam potwierdzonej odpowiedzi. Doprecyzuj dane lub zależność w pytaniu: '+question,
                    reason=reason,logic_used=True,logic_first=True,
                    answer_path='logic_first_withheld',candidate_text=draft,
                    verification=check,logic_sensor=dict(state=decision['text'],scope='reply_authorization',
                    module_called=True,operator_calls=decision['neural_operator_calls'],
                    result_bound_to_logic=True,verification_coverage=check.get('scope'),
                    free_language_interpretation_verified=False))

    def answer(self,context,question,logic_mode=None):
        self.logic.verify()
        try:
            set_result=self.sets.try_request(context,question)
        except ValueError as error:
            return self._withhold(question,'set_input_requires_clarification',dict(state='U',scope='finite_set_input_validation',detail=str(error)))
        if set_result is not None:return {**set_result,'logic_first':True}
        try:
            formal=self.logic.try_request(question,mode=logic_mode)
        except ValueError as error:
            return self._withhold(question,'formal_input_requires_clarification',dict(state='U',scope='formal_input_validation',detail=str(error)))
        if formal is not None:
            return {**formal,'logic_first':True}
        # Before generation establish whether the complete requested relation
        # and explicit source facts fall within the verified grammar.
        preparation=self.verifier.inspect(context,question,'Nie wiem.')
        if 'expected' not in preparation or not preparation.get('proof'):
            return self._withhold(question,'evidence_or_interpretation_unconfirmed',preparation)
        draft=self._generate(context,question)
        check=self.verifier.inspect(context,question,draft['text'],draft.get('termination','token_budget'))
        if check['state']!='T':
            return self._withhold(question,'generated_association_not_verified',check,draft=draft['text'])
        return {**draft,'status':'answered','logic_used':True,'logic_first':True,
                'answer_path':'logic_first_verified_association','verification':check,
                'logic_sensor':dict(state='T',scope='explicit_conversation_facts',
                module_called=True,result_bound_to_logic=True,
                free_language_interpretation_verified=True,
                verification_scope='Only the fully parsed explicit facts recorded in verification.proof')}
