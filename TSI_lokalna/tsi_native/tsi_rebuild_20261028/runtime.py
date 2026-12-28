"""One entry point for the reader and the existing protected TSI logic module.

Raw reader benchmarks remain separate. Formal answers carry their computation
path and module trace; they are not described as language-generator answers.
"""
import re
import hashlib
import json
import copy
from collections.abc import Mapping
from pathlib import Path
from torch import nn
from mandatory_logic_runtime import MandatoryLogic
from .output_constructor import OutputConstructor,MissingFields
from .response_planner import ResponsePlanner
from .agreement import Agreement
from .discourse import Discourse
from .statement_reader import StatementReader
from .context_reader import ContextReader
from .context_questions import ContextQuestions
from .context_commands import ContextCommands
from .courtesy import reply as courtesy_reply


def load_runtime(run=None):
    """Production entry point: missing or altered protected assets abort loading."""
    from .dictionary_read import load_model,current_run
    root=Path(__file__).parent
    manifest=json.loads((root/'CURRENT_RUNTIME.json').read_text(encoding='utf-8'))
    if manifest.get('format')!='tsi-protected-runtime/1':raise ValueError('Unknown runtime manifest')
    for asset in manifest['protected_assets']:
        relative=Path(asset['path'])
        if relative.is_absolute() or '..' in relative.parts:raise ValueError('Invalid protected asset path')
        actual=hashlib.sha256((root.parent/relative).read_bytes()).hexdigest()
        if actual!=asset['sha256']:raise RuntimeError('Protected asset changed: '+asset['path'])
    if run is None and current_run()!=manifest['reader_run']:raise RuntimeError('Reader pointer changed without runtime deployment')
    if run is None:
        from .snapshots import SnapshotQueue
        queue=SnapshotQueue(root/'runs'/manifest['reader_run']/'snapshots')
        if queue.pointers()['latest']!=manifest['reader_checkpoint']['snapshot']:
            raise RuntimeError('Training changed the active checkpoint; qualify and deploy it first')
    from .application_tasks import TaskMemory
    runtime=TSIRuntime(load_model(run or manifest['reader_run']),task_memory=TaskMemory(root/'runtime/task_memory.sqlite'))
    runtime.logic.verify()
    return runtime


class TSIRuntime(nn.Module):
    def __init__(self,reader,logic=None,task_memory=None):
        super().__init__();self.reader=reader;self.logic=logic if logic is not None else MandatoryLogic()
        self.logic.eval().requires_grad_(False)
        self.output_constructor=OutputConstructor()
        from .application_tasks import ApplicationTasks
        self.application_tasks=ApplicationTasks(memory=task_memory)
        self.response_planner=ResponsePlanner()
        self.agreement=Agreement();self.discourse=Discourse();self.statement_reader=StatementReader();self.context_reader=ContextReader();self.context_questions=ContextQuestions();self.context_commands=ContextCommands()

    def respond_lemmas(self,data,*,number=None,person=None,negative=False,tense='present',mood='indicative',gender=None,aspect=None,predicate_lexeme=None,object_case=None,object_number=None,object_lexeme=None,**response_options):
        prepared=self.agreement.prepare(data,number=number,person=person,negative=negative,tense=tense,mood=mood,gender=gender,aspect=aspect,predicate_lexeme=predicate_lexeme,object_case=object_case,object_number=object_number,object_lexeme=object_lexeme)
        if prepared['status']!='prepared':return prepared
        out=self.respond(prepared['data'],**response_options)
        return {**out,'automatic_agreement':True,'selected_forms':prepared['data'],
            'grammatical_agreement':prepared['agreement'],'object_case':prepared['object_case'],
            'grammar_sha256':prepared['grammar_sha256'],'native_morphology_engine_used':False}

    def respond_clauses(self,clauses,entities=None,**response_options):
        prepared=self.discourse.prepare(clauses,entities or {},self.agreement)
        if prepared['status']!='prepared':return prepared
        data={};roles={};groups=[]
        for index,clause in enumerate(prepared['clauses']):
            fields=[]
            for role,value in clause['data'].items():
                name=f'clause{index}_{role}';data[name]=value;roles[name]=role;fields.append(name)
            groups.append(dict(fields=fields,connector=clause['connector']))
        out=self.respond(data,instructions=dict(roles=roles,groups=groups),**response_options)
        return {**out,'reference_bindings':prepared['bindings'],'reference_scope':prepared['reference_scope'],
            'clause_agreement':[c['agreement'] for c in prepared['clauses']]}

    def respond_context(self,text,**response_options):
        context=self.context_reader.prepare(text,self.statement_reader,self.agreement)
        if context['status']!='prepared':return context
        out=self.respond_clauses(context['clauses'],context['entities'],**response_options)
        return {**out,'context_readings':context['readings'],'context_entities':context['entities'],'roles_supplied_by_user':False}

    def answer_from_context(self,context,question,**response_options):
        reading=self.context_reader.prepare(context,self.statement_reader,self.agreement)
        if reading['status']!='prepared':return reading
        prepared=self.context_questions.prepare(reading,question,self.discourse,self.agreement)
        if prepared['status']!='prepared':return prepared
        out=self.respond({'answer':', '.join(prepared['answers'])},order=['answer'],**response_options)
        return {**out,'context_answers':prepared['answers'],'context_evidence':prepared['evidence'],
            'question_role':prepared['question_role'],'question_all_tokens_assigned':True,'reference_scope':'current_request'}

    def execute_context_command(self,context,command,sentence_ids=None,**response_options):
        reading=self.context_reader.prepare(context,self.statement_reader,self.agreement)
        if reading['status']!='prepared':return reading
        prepared=self.context_commands.prepare(reading,command,self.discourse,self.agreement,sentence_ids)
        if prepared['status']!='prepared':return prepared
        out=self.respond({'answer':prepared['output']},order=['answer'],terminal='',**response_options)
        return {**out,'context_operation':prepared['operation'],'command_evidence':prepared['evidence'],
            'command_details':prepared['details'],'sentence_ids':prepared['sentence_ids'],
            'all_command_tokens_assigned':True,'reference_scope':'current_request'}

    def read_statement(self,text):
        return self.statement_reader.read(text,self.agreement)

    def respond_text(self,text,**response_options):
        reading=self.read_statement(text)
        if reading['status']!='read':return reading
        out=self.respond(reading['data'],**response_options)
        return {**out,'statement_reading':reading,'roles_supplied_by_user':False}

    def inflect(self,lemma,**features):
        from .inflections import InflectionLexicon
        return InflectionLexicon().select(lemma,**features)

    def respond_inflected(self,data,**response_options):
        resolved={};issues={}
        for name,spec in data.items():
            if not isinstance(spec,dict) or set(spec)-{'lemma','features'} or 'lemma' not in spec:raise ValueError('Lemma and grammatical features required')
            selected=self.inflect(spec['lemma'],**spec.get('features',{}))
            if selected['status']!='selected':issues[name]=selected
            else:resolved[name]=selected['form']
        if issues:return dict(status='needs_inflection_data',text='',fields=issues)
        result=self.respond(resolved,**response_options)
        return {**result,'inflection_source':'local_TSI_SQLite','native_morphology_engine_used':False}

    def _construct(self,data,steps,engine,hint_strength):
        config=getattr(self.reader,'config',{})
        if engine=='auto':engine='neural' if config.get('plan_decoder') else 'matrix'
        if engine=='matrix':return self.output_constructor.construct(data,steps)
        if engine!='neural' or not config.get('plan_decoder'):raise ValueError('A trained neural plan checkpoint is required')
        from .plan_decoder import execute_matrix
        try:source,matrix=self.output_constructor.compile(data,steps)
        except MissingFields as error:return dict(status='needs_data',text='',missing_fields=error.fields,answer_path='learned_plan_decoder',raw_reader_generation_used=False)
        # No reference answer is sent to the decoder. The matrix executor is
        # called only AFTER generation to verify the result; never as fallback.
        out=execute_matrix(self.reader,source,matrix,hint_strength)
        expected=self.output_constructor(source,matrix).tolist()
        matches=out['token_ids']==expected
        return {**out,'status':'constructed' if matches and out['utf8_valid'] else 'execution_error',
            'answer_path':'learned_plan_decoder','plan_match':matches,'raw_reader_generation_used':True,
            'reference_used_for_verification_only':True,'all_steps_executed':out['plan_complete']}

    def respond(self,data,order=None,steps=None,terminal='.',instructions=None,engine='auto',hint_strength=1.):
        if order is not None and steps is not None:raise ValueError('Specify order or explicit steps')
        self.logic.verify();self.output_constructor.verify()
        if not isinstance(data,Mapping):raise ValueError('Data mapping required')
        data=dict(data)
        if order is None and steps is None:
            if instructions is not None and not isinstance(instructions,dict):raise ValueError('Instruction mapping required')
            instructions=copy.deepcopy(instructions or {})
            instructions.setdefault('terminal',terminal)
            plan=self.response_planner.build(data,instructions)
            if plan['status']!='planned':return {**plan,'answer_path':'dynamic_output_plan','raw_reader_generation_used':False}
            result=self._construct(data,plan['steps'],engine,hint_strength)
            return {**result,'planning':'dynamic_role_matrix','plan_id':plan['plan_id'],'clauses':plan['clauses'],'plan_frozen_during_output':True}
        if instructions is not None:raise ValueError('Planning instructions conflict with an explicit plan')
        if steps is None:
            if not isinstance(order,(list,tuple)) or not order:raise ValueError('Ordered fields required')
            steps=[]
            for i,name in enumerate(order):
                if i:steps.append({'literal':' '})
                steps.append({'field':name})
            if terminal:steps.append({'literal':terminal})
        return self._construct(data,steps,engine,hint_strength)

    def forward(self,source,prefix,task='copy'):
        self.logic.verify()
        return self.reader(source,prefix,task=task)

    def answer(self,text,task='auto',mode=None,max_tokens=48,language='pl',context=None,session='local'):
        if task not in ('auto','logic','copy','field','compose','compose_lemmas','read_statement','compose_text','compose_context','ask_context','context_command','courtesy','application'):raise ValueError('Unsupported task')
        if not isinstance(text,str) or not text.strip():raise ValueError('Empty request')
        if task in ('auto','courtesy'):
            polite=courtesy_reply(text,language)
            if polite is not None:return polite
            if task=='courtesy':return dict(status='needs_instruction',text='',reason='not_a_complete_courtesy_act')
        if task=='application':
            prepared=json.loads(text)
            return self.application_tasks.reply('',self.respond,context=context,session=session,language=language,prepared=prepared)
        if task=='context_command':
            request=json.loads(text)
            if not isinstance(request,dict) or set(request)-{'context','command','sentence_ids'} or not {'context','command'}<=set(request):raise ValueError('Context and command required')
            return self.execute_context_command(**request)
        if task=='ask_context':
            request=json.loads(text)
            if not isinstance(request,dict) or set(request)!={'context','question'}:raise ValueError('Context and question required')
            return self.answer_from_context(**request)
        if task=='compose_context':return self.respond_context(text)
        if task=='read_statement':return self.read_statement(text)
        if task=='compose_text':return self.respond_text(text)
        if task=='compose':
            plan=json.loads(text)
            if not isinstance(plan,dict) or set(plan)-{'data','order','steps','terminal','instructions','engine','hint_strength'}:raise ValueError('Invalid construction request')
            return self.respond(**plan)
        if task=='compose_lemmas':
            plan=json.loads(text)
            allowed={'data','number','person','negative','tense','mood','gender','aspect','predicate_lexeme','object_case','object_number','object_lexeme','order','steps','terminal','instructions','engine','hint_strength'}
            if not isinstance(plan,dict) or set(plan)-allowed:raise ValueError('Invalid lemma construction request')
            return self.respond_lemmas(**plan)
        if task in ('auto','logic'):
            # Preserve the former explicit, fully delimited instruction protocol.
            protocol=re.fullmatch(r'LOGIC\s+(binary|ternary)\s+(.+)',text.strip(),re.I)
            if protocol:
                declared,expression=protocol.groups();declared=declared.lower()
                if mode is not None and mode!=declared:raise ValueError('Conflicting logic mode')
                # Earlier lessons used prefix AND T F; the operator parser uses
                # infix T AND F. Translate the complete syntax, never its value.
                prefix=re.fullmatch(r'(AND|OR|XOR|XNOR|NAND|NOR|IMPLIES|EQUIV)\s+([TFU])\s+([TFU])',expression,re.I)
                if prefix:
                    op,left,right=prefix.groups();expression=f'{left} {op} {right}'
                result=self.logic.solve(expression,declared)
            else:result=self.logic.try_request(text,mode)
            if result is not None:return {**result,'termination':'formal_completion','raw_reader_generation_used':False}
            if task=='logic':raise ValueError('No complete formal logical expression')
        if task=='auto':
            result=self.application_tasks.reply(text,self.respond,context=context,session=session,language=language)
            if result is not None:return {**result,'logic_used':False,'automatic_task_route':True}
            if re.search(r'\?(slowo|typ|znaczenie)=$',text):task='field'
            else:
                message='Specify the task and provide the required data.' if language=='en' else 'Doprecyzuj zadanie i podaj potrzebne dane.'
                result=self.respond({'message':message},steps=[{'field':'message'}])
                if result.get('status')=='constructed':result['status']='needs_instruction'
                return {**result,'logic_used':False,'automatic_task_route':True,'copy_fallback_used':False}
        result=self.reader.generate(text+' =' if task=='copy' else text,max_tokens=max_tokens,task=task)
        return {**result,'answer_path':'learned_reader','logic_used':False,'raw_reader_generation_used':True}
