"""Joint raw-response curriculum, starting from the current learning head.

No answer plan is supplied at inference. Repetition is measured separately
from answering questions. Old runtime weights remain pinned and unchanged.
"""
import json,os,sys,time,re
from pathlib import Path
ROOT=Path(__file__).parent
sys.path.insert(0,str(ROOT/'lightning_runtime'))
import torch
from pytorch_lightning import Trainer,Callback
from pytorch_lightning.callbacks import ModelCheckpoint
from pytorch_lightning.loggers import CSVLogger
from train_lightning_tsi_20261101 import TSITraining,evaluate,export,loader
from dialogue_generator_20261101 import loss,generate
from context_training_objective_20261101 import training_loss
from field_relation_curriculum_20261101 import relation_pairs
from tsi_rebuild_20261028.snapshots import SnapshotQueue,_json
from tsi_rebuild_20261028.learning_head import head_run,advance

policy_path=ROOT/'TSI_LEARNING_POLICY.json'
POLICY=json.loads(policy_path.read_text(encoding='utf-8')) if policy_path.exists() else {}
REPLAY_THREE='--replay-3to1' in sys.argv or POLICY.get('mode')=='fixed_3to1'
COMPOUND='--compound' in sys.argv
VARIED='--varied' in sys.argv or REPLAY_THREE or COMPOUND
GATE_SUPERVISION='--gate-supervision' in sys.argv
POINTER='--pointer' in sys.argv or GATE_SUPERVISION or VARIED
ALIGNMENT='--alignment' in sys.argv or POINTER
RUN='dialogue-foundation-joint-20261101-7' if REPLAY_THREE else 'dialogue-foundation-joint-20261101-5' if VARIED else 'dialogue-foundation-joint-20261101-4' if GATE_SUPERVISION else 'dialogue-foundation-joint-20261101-3' if POINTER else 'dialogue-foundation-joint-20261101-2' if ALIGNMENT else 'dialogue-foundation-joint-20261101-1'
if '--run' in sys.argv:
    RUN=sys.argv[sys.argv.index('--run')+1]
    if not re.fullmatch(r'dialogue-foundation-joint-\d{8}-\d+',RUN):
        raise ValueError('Expected a local dialogue-foundation run name')

def aligned_loss(model,rows):
    from dialogue_generator_20261101 import pack,logits
    from tsi_rebuild_20261028.core import encode
    attention=[];gate_values=[]
    def options(module,args,kwargs):
        return args,{**kwargs,'need_weights':True,'average_attn_weights':False}
    def capture(module,args,output):attention.append(output[1])
    layer=model.decoder.layers[-1].multihead_attn
    handles=[layer.register_forward_pre_hook(options,with_kwargs=True),layer.register_forward_hook(capture)]
    if GATE_SUPERVISION:
        handles.append(model.dialogue_copy_gate.register_forward_hook(lambda m,a,o:gate_values.append(o)))
    try:
        source,prefix,target=pack(rows,next(model.parameters()).device)
        scores=logits(model,source,prefix)
    finally:
        for handle in handles:handle.remove()
    if REPLAY_THREE:
        token_loss=torch.nn.functional.cross_entropy(scores.transpose(1,2),target,ignore_index=-100,reduction='none')
        nll=(token_loss.sum(1)/(target!=-100).sum(1).clamp_min(1)).mean()
    else:nll=torch.nn.functional.cross_entropy(scores.transpose(1,2),target,ignore_index=-100)
    probabilities=attention[0].mean(1)
    selected=[];per_example_alignment=[]
    for i,row in enumerate(rows):
        from dialogue_copy_alignment_20261102 import aligned_positions
        positions=aligned_positions(row['source'],row['answer'])
        if not positions:
            per_example_alignment.append(nll*0);continue
        row_values=[probabilities[i,j,k] for j,k in positions]
        selected.extend(row_values)
        per_example_alignment.append(-torch.stack(row_values).clamp_min(1e-9).log().mean())
    alignment=torch.stack(per_example_alignment).mean() if REPLAY_THREE else -torch.stack(selected).clamp_min(1e-9).log().mean() if selected else nll*0
    gate_loss=nll*0
    if GATE_SUPERVISION:
        desired=torch.zeros_like(target,dtype=torch.float32)
        for i,row in enumerate(rows):
            from dialogue_copy_alignment_20261102 import aligned_positions
            for target_position,_ in aligned_positions(row['source'],row['answer']):desired[i,target_position]=1.
        valid=target!=-100
        gate_loss=torch.nn.functional.binary_cross_entropy_with_logits(gate_values[0].squeeze(-1)[valid],desired[valid])
    return nll+.5*alignment+.5*gate_loss

def examples():
    pairs=[('czyta','list'),('niesie','plecak'),('rysuje','koło'),('otwiera','okno')]
    rows=[]
    for name in ('Ola','Jan','Ewa','Adam'):
        for verb,obj in pairs:
            sentence=f'{name} {verb} {obj}.'
            rows.append(dict(source='U: Powtórz: '+sentence+'\nA:',answer=sentence,kind='repetition'))
            rows.append(dict(source=f'U: {sentence}\nCo robi {name}?\nA:',answer=sentence,kind='source_answer'))
    # Reviewed elementary dialogue examples; these are training targets only.
    for question,answer in [
        ('Cześć, jak się nazywasz?','Cześć! Nazywam się TSI.'),
        ('Co możesz dla mnie zrobić?','Mogę pomóc w obliczeniach i pracy z tekstem.'),
        ('Nie rozumiem zadania.','Pokaż treść zadania. Wyjaśnimy je krok po kroku.'),
        ('Chcę napisać opowieść. Od czego zacząć?','Wybierz bohatera, jego cel i przeszkodę.'),
        ('Dziękuję za pomoc.','Proszę bardzo. Możemy przejść do następnego zadania.'),
        ('Nie podałem godziny spotkania. Kiedy jest?','Nie znam godziny spotkania. Podaj ją, proszę.'),
        ('Co oznacza dodawanie?','Dodawanie łączy wielkości w sumę.'),
        ('Jak uczyć się nowego słowa?','Poznaj jego znaczenie i użyj go w kilku zdaniach.'),
    ]:rows.append(dict(source='U: '+question+'\nA:',answer=answer,kind='dialogue_training'))
    return rows

def probes():
    return [
        dict(source='U: Powtórz: Ola czyta list.\nA:',answer='Ola czyta list.',kind='seen_repetition'),
        dict(source='U: Ola czyta list.\nCo robi Ola?\nA:',answer='Ola czyta list.',kind='seen_source_answer'),
        dict(source='U: Adam otwiera okno.\nCo robi Adam?\nA:',answer='Adam otwiera okno.',kind='seen_source_answer'),
        dict(source='U: Cześć, jak się nazywasz?\nA:',answer='Cześć! Nazywam się TSI.',kind='seen_dialogue'),
        dict(source='U: Powtórz: Iga ogląda mapę.\nA:',answer='Iga ogląda mapę.',kind='unseen_repetition'),
        dict(source='U: Iga ogląda mapę.\nCo robi Iga?\nA:',answer='Iga ogląda mapę.',kind='unseen_source_answer'),
        dict(source='U: Jan niesie plecak.\nJaką czynność wykonuje Jan?\nA:',answer='Jan niesie plecak.',kind='unseen_question'),
        dict(source='U: Jak się nazywasz?\nA:',answer='Cześć! Nazywam się TSI.',kind='unseen_dialogue'),
    ]

def varied_examples():
    import re
    names=('Ola','Jan','Ewa','Adam','Maja','Piotr','Zofia','Bartek','Kasia','Tomek','Ania','Paweł')
    actions=('czyta list','niesie plecak','rysuje koło','otwiera okno','pisze list','czyta książkę','pakuje torbę','ogląda obraz')
    source=[]
    for name in names:
        for action in actions:
            sentence=name+' '+action+'.'
            source.append(dict(source='U: '+sentence+'\nCo robi '+name+'?\nA:',answer=sentence,kind='source_answer'))
    dialogues=[]
    groups=[
      (('Cześć, jak się nazywasz?','Przedstaw się.','Kim jesteś?','Jak ci na imię?','Jak mam się do ciebie zwracać?','Kto mi odpowiada?'), 'Cześć! Nazywam się TSI.'),
      (('Co możesz dla mnie zrobić?','W czym możesz pomóc?','Jakie masz możliwości?','Do czego służysz?','Potrzebuję pomocy przy tekście.'),'Mogę pomóc w obliczeniach i pracy z tekstem.'),
      (('Nie rozumiem zadania.','Mam kłopot z zadaniem.','Pomóż mi zrozumieć zadanie.','Nie wiem, jak zacząć zadanie.'),'Pokaż treść zadania. Wyjaśnimy je krok po kroku.'),
      (('Chcę napisać opowieść. Od czego zacząć?','Jak zacząć opowiadanie?','Pomóż zaplanować opowieść.','Chcę wymyślić historię.'),'Wybierz bohatera, jego cel i przeszkodę.'),
      (('Dziękuję za pomoc.','Dzięki za wyjaśnienie.','To mi pomogło, dziękuję.','Dziękuję, rozumiem.'),'Proszę bardzo. Możemy przejść do następnego zadania.'),
      (('Nie podałem godziny spotkania. Kiedy jest?','Nie znamy godziny spotkania. Czy możesz ją podać?','Termin nie zawiera godziny. O której jest spotkanie?'),'Nie znam godziny spotkania. Podaj ją, proszę.'),
      (('Co oznacza dodawanie?','Czym jest dodawanie?','Wyjaśnij pojęcie dodawania.','Jak rozumieć dodawanie?'),'Dodawanie łączy wielkości w sumę.'),
      (('Jak uczyć się nowego słowa?','Jak zapamiętać znaczenie słowa?','Jak ćwiczyć nowe słownictwo?','Co zrobić z nowym słowem?'),'Poznaj jego znaczenie i użyj go w kilku zdaniach.'),
    ]
    for questions,answer in groups:
        dialogues.extend(dict(source='U: '+q+'\nA:',answer=answer,kind='dialogue_training') for q in questions)
    data=json.loads((ROOT/'dialogue_data/polish-dialogue-curriculum.json').read_text(encoding='utf-8'))
    copying=[r for r in examples() if r['kind']=='repetition'];seen={r['answer'] for r in copying}
    for row in data['train']:
        answer=row['answer'].strip()
        if 4<=len(answer.split()) and len(answer.encode())<=120 and re.search(r'[.!?]$',answer) and answer not in seen:
            copying.append(dict(source='U: Powtórz: '+answer+'\nA:',answer=answer,kind='diverse_repetition'))
            seen.add(answer)
        if len(copying)==192:break
    if not copying:raise RuntimeError('Missing diverse repetition data')
    # Equal category weights, so dialogue is no longer outnumbered by copying.
    count=max(len(source),len(copying))
    return [pool[i%len(pool)] for i in range(count) for pool in (source,copying,dialogues)]

def active_probes():
    rows=probes()
    if COMPOUND:
        from compound_curriculum_20261101 import probes as compound_probes
        rows=rows+compound_probes()
    return rows

def responses(model):
    rows=active_probes()
    out=generate(model,[r['source'] for r in rows],max_tokens=144 if COMPOUND else 112)
    outputs=[dict(**r,**v,exact=r['answer']==v['text']) for r,v in zip(rows,out)]
    return dict(exact=sum(r['exact'] for r in outputs),total=len(rows),outputs=outputs,
                basic_exact=sum(r['exact'] for r in outputs[:8]),basic_total=8,
                compound_exact=sum(r['exact'] for r in outputs[8:]),compound_total=max(0,len(rows)-8),
                references_sent_to_generation=False,scope='explicit compound clauses and retained basics' if COMPOUND else 'elementary controlled dialogue; not general conversation')

class Student(TSITraining):
    def __init__(self,parent):
        super().__init__(parent)
        if COMPOUND:
            from compound_curriculum_20261101 import lessons
            self.lessons=lessons()
        else:self.lessons=varied_examples() if VARIED else examples()
        self.order=[];self.cursor=0
        curriculum=parent.get('foundation_curriculum',{})
        version='compound/1' if COMPOUND else 'varied/1' if VARIED else 'simple/1'
        if curriculum.get('version')==version:
            self.order=curriculum.get('order',[]);self.cursor=curriculum.get('cursor',0)
        self.replay_schedule=None
        if REPLAY_THREE:
            from replay_three_to_one_20261101 import ReplaySchedule,new_lessons
            self.replay_schedule=ReplaySchedule(self.lessons,new_lessons(),self.rng,parent.get('replay_schedule_3to1'),
                stratified=POLICY.get('language_replay_selection')=='one_source_answer_one_copy_one_dialogue',
                priority_answers=parent.get('dialogue_replay_priorities',[]))
    def configure_optimizers(self):
        optimizer=super().configure_optimizers();groups=[]
        for group in optimizer.param_groups:
            selections={}
            for name,param in zip(group['parameter_names'],group['params']):
                rate=.001 if name.startswith(('dialogue_output.','dialogue_copy_gate.')) else .0001 if name.startswith('decoder.') else .00001
                selections.setdefault(rate,[]).append((name,param))
            for rate,entries in selections.items():
                groups.append({**group,'lr':rate,'params':[p for n,p in entries],'parameter_names':[n for n,p in entries]})
        optimizer.param_groups=groups;return optimizer
    def training_step(self,batch,batch_idx):
        self.step_started=time.perf_counter()
        if self.replay_schedule is not None:
            rows=self.replay_schedule.next()
            with (self.report_root/'language-lessons.jsonl').open('a',encoding='utf-8') as stream:
                stream.write(json.dumps(dict(update=self.global_step+1,examples=rows),ensure_ascii=False)+'\n')
        else:
            if self.cursor>=len(self.order):
                self.order=list(range(len(self.lessons)));self.rng.shuffle(self.order);self.cursor=0
            indices=self.order[self.cursor:self.cursor+4];self.cursor+=len(indices)
            rows=[self.lessons[i] for i in indices]
            if VARIED:rows.append(self.rng.choice(examples()))
        generation=aligned_loss(self.model,rows) if ALIGNMENT else loss(self.model,rows)
        replay=training_loss(self.model,relation_pairs(self.rng,4),self.rng,self.data)
        total=generation+2*replay
        self.losses.append(float(total.detach()))
        self.log_dict(dict(train_loss=total,generation_loss=generation,retention_loss=replay),on_step=True,batch_size=len(rows))
        return total
    def on_save_checkpoint(self,checkpoint):
        if self.replay_schedule is not None:
            self.replay_schedule.commit()
            checkpoint['replay_schedule_3to1']=self.replay_schedule.state()
            self.parent['replay_schedule_3to1']=self.replay_schedule.state()
        super().on_save_checkpoint(checkpoint)
        checkpoint['lesson_order']=self.order;checkpoint['lesson_cursor']=self.cursor
        self.parent['foundation_curriculum']=dict(order=self.order,cursor=self.cursor,version='compound/1' if COMPOUND else 'varied/1' if VARIED else 'simple/1')
    def on_train_batch_end(self,outputs,batch,batch_idx):
        if self.replay_schedule is not None:self.replay_schedule.commit()
        super().on_train_batch_end(outputs,batch,batch_idx)
        if self.replay_schedule is not None and self.replay_schedule.order is not None and self.replay_schedule.cursor>=len(self.replay_schedule.order):
            self.trainer.should_stop=True
        if self.replay_schedule is not None and self.global_step%5==0:
            _json(self.report_root/'status.json',dict(state='training',engine='pytorch_lightning',updates=self.global_step,
                absolute_step=self.parent['step']+self.global_step,loss=self.losses[-1],step_seconds=self.durations[-1],
                language_replays=self.replay_schedule.replayed,language_new=self.replay_schedule.introduced,language_ratio='3:1'))
    def on_after_backward(self):
        if self.global_step==0:
            gradients={prefix:sum(float(p.grad.norm()) for n,p in self.model.named_parameters() if n.startswith(prefix) and p.grad is not None)
                       for prefix in ('embedding.','encoder.','decoder.','timdr.','dialogue_output.','context_reader.')}
            _json(self.report_root/'gradients.json',gradients)
            if not all(gradients.values()):raise RuntimeError('Missing joint gradient')
        if any(not torch.isfinite(p.grad).all() for p in self.model.parameters() if p.grad is not None):
            raise RuntimeError('Non-finite gradient; do not save damaged weights')
    def on_load_checkpoint(self,checkpoint):
        super().on_load_checkpoint(checkpoint)
        self.order=checkpoint['lesson_order'];self.cursor=checkpoint['lesson_cursor']
        if self.replay_schedule is not None and 'replay_schedule_3to1' in checkpoint:
            from replay_three_to_one_20261101 import ReplaySchedule,new_lessons
            self.replay_schedule=ReplaySchedule(self.lessons,new_lessons(),self.rng,checkpoint['replay_schedule_3to1'])

class Checks(Callback):
    def __init__(self,root,baseline,baseline_responses):
        self.root=root;self.baseline=baseline;self.history=[];self.baseline_responses=baseline_responses
        self.previous_forgotten=set()
    def on_train_batch_end(self,trainer,module,outputs,batch,batch_idx):
        if (self.root/'STOP').exists():trainer.should_stop=True
        if trainer.global_step%30:return
        evaluation_id=str(os.getpid())+'-'+str(trainer.global_step)
        evaluation_step=module.parent['step']+trainer.global_step
        _json(self.root/'evaluation.json',dict(state='running',evaluation_id=evaluation_id,step=evaluation_step))
        answer=responses(module.model);reading=evaluate(module.model)
        regressions=[name for name in ('context','transfer') if reading[name]['exact']<self.baseline[name]['exact']-2]
        regressions += ['retained_'+name for name in ('copy','fields','plan') if reading['retained'][name]['exact']<self.baseline['retained'][name]['exact']-1]
        if not reading['retained']['logic_verified']:regressions.append('formal_rules')
        reading_regressions=list(regressions)
        from dialogue_retention_guard_20261101 import forgotten
        lost=forgotten(self.baseline_responses,answer)
        identities={row['source'] for row in lost}
        persistent=bool(identities & self.previous_forgotten)
        self.previous_forgotten=identities
        if lost:regressions.append('dialogue_retention')
        self.history.append(answer['exact'])
        _json(self.root/f'check-{trainer.global_step:04d}.json',dict(responses=answer,reading=reading,regressions=regressions,forgotten_responses=lost))
        _json(self.root/'live-answers.json',dict(step=evaluation_step,evaluation_id=evaluation_id,**answer,regressions=regressions))
        _json(self.root/'evaluation.json',dict(state='complete',evaluation_id=evaluation_id,step=evaluation_step))
        print(json.dumps(dict(event='raw_answers',updates=trainer.global_step,exact=answer['exact'],total=answer['total'],answers=[r['text'] for r in answer['outputs']],regressions=regressions),ensure_ascii=False),flush=True)
        module.train()
        # Stop a demonstrably ineffective block for diagnosis, not endless repeats.
        if reading_regressions or len(lost)>=2 or persistent or len(self.history)>=4 and max(self.history[-3:])==0:trainer.should_stop=True

def main():
    torch.set_num_threads(2);base=ROOT/'tsi_rebuild_20261028/runs';parent_run=head_run()
    parent=SnapshotQueue(base/parent_run/'snapshots').load()
    if REPLAY_THREE and POLICY.get('prioritize_lost_answers'):
        assessment_path=base/parent_run/'assessment.json'
        if assessment_path.exists():
            previous_assessment=json.loads(assessment_path.read_text(encoding='utf-8'))
            priorities=[r['previous_text'] for r in previous_assessment.get('forgotten_responses',[])]
            parent={**parent,'dialogue_replay_priorities':priorities}
    if POINTER:
        from context_span_reader_20261101 import load_student
        upgraded=load_student(parent,upgrade_dialogue_pointer=True)
        states=upgraded.state_dict()
        parent={**parent,'config':upgraded.config,'weights':{k:v for k,v in states.items() if not k.startswith('context_reader.')},
                'context_reader_weights':{k:v for k,v in states.items() if k.startswith('context_reader.')}}
        del upgraded
    root=base/RUN;root.mkdir()
    _json(root/'process.json',dict(pid=os.getpid(),run=RUN))
    _json(root/'status.json',dict(state='preparing',pid=os.getpid(),parent_run=parent_run))
    _json(root/'origin.json',dict(parent_run=parent_run,step=parent['step'],optimizer_preserved=True,rng_preserved=True,training_source_alignment=ALIGNMENT,training_copy_gate_supervision=GATE_SUPERVISION,
        dialogue_replay_priorities=parent.get('dialogue_replay_priorities',[]),language_replay_policy=POLICY if REPLAY_THREE else None))
    try:
        module=Student(parent);module.report_root=root
        _json(root/'curriculum.json',dict(examples=module.lessons,probes=active_probes(),stage='compound sentences: explicit subjects with i/a' if COMPOUND else 'three repetitions then one new lesson' if REPLAY_THREE else 'varied elementary sentences and balanced dialogue' if VARIED else 'elementary raw sentences and questions',full_targets=True,
            language_replay_policy=dict(replay=3,new=1,unit='examples',new_without_replacement=True) if REPLAY_THREE else None))
        baseline=evaluate(module.model);_json(root/'baseline-reading.json',baseline)
        before_responses=responses(module.model)
        _json(root/'baseline-responses.json',before_responses);module.train()
        engine=Trainer(accelerator='auto',devices=1,max_steps=180,max_epochs=-1,max_time='00:01:00:00',
            callbacks=[ModelCheckpoint(dirpath=root/'checkpoints',save_last=True,save_top_k=0,every_n_train_steps=10),Checks(root,baseline,before_responses)],
            logger=CSVLogger(str(root),name='metrics'),enable_progress_bar=False,enable_model_summary=False,
            gradient_clip_val=1.,log_every_n_steps=1,num_sanity_val_steps=0)
        engine.fit(module,train_dataloaders=loader(180));engine.save_checkpoint(root/'checkpoints/final.ckpt')
        result=dict(reading=evaluate(module.model),responses=responses(module.model),updates=engine.global_step,
                    qualified_for_deployment=False,stage='elementary raw generation')
        from dialogue_retention_guard_20261101 import forgotten
        result['forgotten_responses']=forgotten(before_responses,result['responses'])
        _json(root/'assessment.json',result)
        payload=export(module,engine,parent_run,root);advance(RUN,parent_run)
        _json(root/'status.json',dict(state='finished',step=payload['step'],responses=result['responses']['exact'],total=result['responses']['total']))
    except BaseException as error:
        _json(root/'status.json',dict(state='failed',error=repr(error)));raise

if __name__=='__main__':main()
