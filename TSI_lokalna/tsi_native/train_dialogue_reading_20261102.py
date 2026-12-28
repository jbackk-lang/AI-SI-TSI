"""Bounded joint continuation: predicate/number reading and retained dialogue.

Answers are training targets only. Evaluation calls raw autoregressive output.
One latest lineage, optimizer moments and RNG preserved. No runtime rollback.
"""
import json, os, sys, time
from pathlib import Path
import torch
import train_dialogue_foundation_20261101 as foundation
from train_lightning_tsi_20261101 import evaluate, export, loader
from tsi_rebuild_20261028.learning_head import head_run, advance
from tsi_rebuild_20261028.snapshots import SnapshotQueue, _json
from pytorch_lightning import Trainer, Callback
from pytorch_lightning.callbacks import ModelCheckpoint
from pytorch_lightning.loggers import CSVLogger
from dialogue_generator_20261101 import generate

ROOT=Path(__file__).parent
ALIGNMENT_CORRECTION='--alignment-correction' in sys.argv
CORRECTION='--correction' in sys.argv or ALIGNMENT_CORRECTION
RUN='dialogue-reading-joint-20261102-3' if ALIGNMENT_CORRECTION else 'dialogue-reading-joint-20261102-2' if CORRECTION else 'dialogue-reading-joint-20261102-1'
OUT=ROOT/'tsi_rebuild_20261028/runs'/RUN

def row(context,question,answer,kind='reading'):
    return dict(source='U: '+context+'\n'+question+'\nA:',answer=answer,kind=kind)

def lessons():
    values=[]
    names=('Ola','Jan','Ewa','Adam','Maja','Piotr')
    actions=('czyta list','zamyka okno','pakuje torbę','ogląda mapę')
    for i,name in enumerate(names):
        other=names[(i+1)%len(names)]
        for j,action in enumerate(actions):
            second=actions[(j+1)%len(actions)]
            text=f'{name} {action}, a {other} {second}.'
            values.extend((row(text,f'Co robi {name}?',f'{name} {action}.'),
                           row(text,f'Co {second.split()[0]} {other}?',f'{other} {second}.')))
        for count in (5,8,12,16):
            text=f'{name} ma {count} zeszytów. {other} ma {count+3} książek.'
            values.append(row(text,f'Co ma {name}?',f'{name} ma {count} zeszytów.'))
    # Independent English reading, not a translator or external language model.
    for name in ('Alice','Ben','Lucy','Jack'):
        for action in ('opens the window','reads a book','closes the door','carries a bag'):
            values.append(row(f'{name} {action}.',f'What is {name} doing?',f'{name} {action}.','English_reading'))
    values += foundation.examples()
    return values

def probes():
    from compound_curriculum_20261101 import probes as old
    return foundation.probes()+old()+[
        row('Karolina ma 17 zeszytów. Tomasz ma 4 książki.','Co ma Karolina?','Karolina ma 17 zeszytów.'),
        row('Tomasz ma 4 książki. Karolina ma 17 zeszytów.','Co ma Tomasz?','Tomasz ma 4 książki.'),
        row('Marta czyta list, a Marta zamyka okno.','Co czyta Marta?','Marta czyta list.'),
        row('Marta czyta list, a Marta zamyka okno.','Co zamyka Marta?','Marta zamyka okno.'),
        row('Emma opens the window.','What is Emma doing?','Emma opens the window.','English_heldout'),
        row('Oliver reads a book.','What is Oliver doing?','Oliver reads a book.','English_heldout')]

def answers(model):
    cases=probes()
    output=generate(model,[r['source'] for r in cases],max_tokens=144)
    rows=[dict(**r,**out,exact=out['text']==r['answer']) for r,out in zip(cases,output)]
    return dict(exact=sum(r['exact'] for r in rows),total=len(rows),outputs=rows,
                references_sent_to_generation=False)

class Checks(Callback):
    def __init__(self,before,reading):self.before=before;self.reading=reading
    def on_train_batch_end(self,trainer,module,outputs,batch,batch_idx):
        if trainer.global_step%20:return
        current=answers(module.model);retained=evaluate(module.model)
        lost=[i for i,(a,b) in enumerate(zip(self.before['outputs'],current['outputs'])) if a['exact'] and not b['exact']]
        damaged=not retained['retained']['logic_verified'] or any(retained['retained'][key]['exact']<self.reading['retained'][key]['exact'] for key in ('copy','fields','plan'))
        _json(OUT/f'check-{trainer.global_step:04}.json',dict(responses=current,reading=retained,lost=lost))
        _json(OUT/'live-answers.json',dict(updates=trainer.global_step,**current,lost=lost))
        print(json.dumps(dict(event='answers',updates=trainer.global_step,exact=current['exact'],total=current['total'],lost=lost,retention_damaged=damaged),ensure_ascii=False),flush=True)
        module.train()
        if damaged or len(lost)>=2 or (OUT/'STOP').exists():trainer.should_stop=True

class CorrectionStudent(foundation.Student):
    def configure_optimizers(self):
        optimizer=super().configure_optimizers()
        for group in optimizer.param_groups:group['lr']*=.1
        return optimizer
    def training_step(self,batch,batch_idx):
        self.step_started=time.perf_counter()
        # Corrective 3:1 is used only after measured forgetting. Full examples,
        # not fragments or evaluation references, supervise the same network.
        old=foundation.examples()
        from compound_curriculum_20261101 import lessons as compound_lessons
        source=[r for r in old if r['kind']=='source_answer']+compound_lessons()
        copying=[r for r in old if r['kind']=='repetition']
        dialogue=[r for r in old if r['kind']=='dialogue_training']
        rows=[self.rng.choice(source),self.rng.choice(copying),self.rng.choice(dialogue),self.rng.choice(self.lessons)]
        generation=foundation.aligned_loss(self.model,rows)
        from context_training_objective_20261101 import training_loss
        from field_relation_curriculum_20261101 import relation_pairs
        replay=training_loss(self.model,relation_pairs(self.rng,4),self.rng,self.data)
        total=generation+3*replay
        self.losses.append(float(total.detach()))
        self.log_dict(dict(train_loss=total,generation_loss=generation,retention_loss=replay),on_step=True,batch_size=len(rows))
        return total

def main():
    torch.set_num_threads(2)
    lock=ROOT/'dialogue-reading-training-20261102.lock'
    # Exclusive create avoids two simultaneous writers; never ignores a lock.
    with lock.open('x') as handle:
        handle.write(str(os.getpid()));handle.flush()
        try:
            parent_run=head_run()
            parent=SnapshotQueue(ROOT/'tsi_rebuild_20261028/runs'/parent_run/'snapshots').load()
            OUT.mkdir()
            _json(OUT/'process.json',dict(pid=os.getpid(),parent_run=parent_run,parent_step=parent['step']))
            foundation.ALIGNMENT=True;foundation.POINTER=True;foundation.GATE_SUPERVISION=True
            foundation.REPLAY_THREE=False;foundation.VARIED=False;foundation.COMPOUND=False
            module=(CorrectionStudent if CORRECTION else foundation.Student)(parent);module.report_root=OUT
            module.lessons=lessons();module.order=[];module.cursor=0
            _json(OUT/'curriculum.json',dict(train=module.lessons,heldout=probes(),reference_answers_used_only_for_loss=True))
            before=answers(module.model);reading=evaluate(module.model)
            _json(OUT/'baseline.json',dict(responses=before,reading=reading))
            _json(OUT/'live-answers.json',dict(updates=0,**before))
            print(json.dumps(dict(event='baseline',parent=parent_run,step=parent['step'],exact=before['exact'],total=before['total']),ensure_ascii=False),flush=True)
            module.train()
            steps=40 if ALIGNMENT_CORRECTION else 80
            engine=Trainer(accelerator='auto',devices=1,max_steps=steps,max_epochs=-1,max_time='00:00:04:00' if ALIGNMENT_CORRECTION else '00:00:08:00',
                callbacks=[ModelCheckpoint(dirpath=OUT/'checkpoints',save_last=True,save_top_k=0,every_n_train_steps=10),Checks(before,reading)],
                logger=CSVLogger(str(OUT),name='metrics'),enable_progress_bar=False,enable_model_summary=False,
                gradient_clip_val=1.,log_every_n_steps=1,num_sanity_val_steps=0)
            engine.fit(module,train_dataloaders=loader(steps));engine.save_checkpoint(OUT/'checkpoints/final.ckpt')
            after=answers(module.model);retained=evaluate(module.model)
            result=dict(before=before,after=after,reading=retained,updates=engine.global_step,
                        improved=after['exact']>before['exact'],runtime_weights_replaced=False)
            _json(OUT/'assessment.json',result)
            payload=export(module,engine,parent_run,OUT);advance(RUN,parent_run)
            _json(OUT/'status.json',dict(state='finished',step=payload['step'],before=before['exact'],after=after['exact'],total=after['total'],improved=result['improved']))
            print(json.dumps(dict(event='finished',before=before['exact'],after=after['exact'],total=after['total'],step=payload['step']),ensure_ascii=False),flush=True)
        finally:
            handle.close()
            lock.unlink(missing_ok=True)

if __name__=='__main__':main()
