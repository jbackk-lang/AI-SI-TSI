"""A shared answer path with gradients through both preserved cores."""
from definition_matrix_dual import DefinitionMatrixDual, restore_definition_matrix

class JointCoreTSI(DefinitionMatrixDual):
    def forward(self,tokens,prefixes,groups,return_branches=False,chosen_core=None):
        if chosen_core not in (None,1):
            raise ValueError('Shared output uses decoder two; raw core one is a separate diagnostic')
        lp,selection=self.cores[1](tokens,prefixes,groups)
        if return_branches:
            import torch
            return lp,selection,{'chosen_core':torch.ones(len(tokens),dtype=torch.long,device=tokens.device),'route_probabilities':None}
        return lp,selection
    def answer(self,prompt,max_new_tokens=110,core_number=None):
        if core_number not in (None,2):raise ValueError('Shared decoder is two')
        result=super().answer(prompt,max_new_tokens=max_new_tokens,core_number=2)
        result.update(output_mode='shared_fusion' if self.coupling_enabled else 'single_core',active_cores=[1,2] if self.coupling_enabled else [2])
        return result
    def checkpoint(self,template,step):
        payload=super().checkpoint(template,step)
        payload.update(format='tsi_joint_definition_core_v1',joint_gradients=self.joint_gradients,coupling_enabled=self.coupling_enabled,routing='one shared decoder; no routing bypass',active_core_count=2 if self.coupling_enabled else 1,initialization='continuation from preserved, previously trained asymmetric cores')
        return payload

def restore_joint(checkpoint):
    if checkpoint.get('format')=='tsi_logic_operator_joint_v1':
        from logic_operator_joint import restore_logic_operator
        return restore_logic_operator(checkpoint)
    if checkpoint.get('format')=='tsi_logic_frame_joint_v2':
        from logic_frame_joint import restore_logic_frame
        return restore_logic_frame(checkpoint)
    if checkpoint.get('format')=='tsi_logic_student_joint_v1':
        from logic_student_joint import restore_logic_student
        return restore_logic_student(checkpoint)
    if checkpoint.get('format')=='tsi_math_context_joint_v1':
        from math_context_joint import restore_math_context
        return restore_math_context(checkpoint)
    if checkpoint.get('format')=='tsi_math_student_joint_v1':
        from math_student_joint import restore_math_student
        return restore_math_student(checkpoint)
    if checkpoint.get('format')=='tsi_source_learning_joint_v1':
        from source_learning_joint import restore_source_learning
        return restore_source_learning(checkpoint)
    if checkpoint.get('format')=='tsi_rehearsed_joint_v1':
        from rehearsed_joint import restore_rehearsed
        return restore_rehearsed(checkpoint)
    if checkpoint.get('format') not in ('tsi_definition_matrix_dual_v1','tsi_joint_definition_core_v1'):
        raise ValueError('Unsupported shared-core checkpoint')
    model=restore_definition_matrix({**checkpoint,'format':'tsi_definition_matrix_dual_v1'})
    model.__class__=JointCoreTSI
    model.joint_gradients=checkpoint.get('joint_gradients',True)
    model.coupling_enabled=checkpoint.get('coupling_enabled',True)
    return model.eval()
