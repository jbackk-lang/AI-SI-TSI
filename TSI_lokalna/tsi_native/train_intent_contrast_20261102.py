"""Joint intent contrast with a small raw-output retention guard every update.

Previously accepted responses become explicit rehearsal items, not held-out
evidence. Novel paraphrases are measured separately. No answer substitutions.
"""
import json,os,re,time
from pathlib import Path
import torch
from torch.nn import functional as F
import train_dialogue_foundation_20261101 as f
from train_lightning_tsi_20261101 import evaluate,export,loader
from dialogue_generator_20261101 import generate,pack,logits
from context_training_objective_20261101 import training_loss
from field_relation_curriculum_20261101 import relation_pairs
from tsi_rebuild_20261028.learning_head import head_run,advance
from tsi_rebuild_20261028.snapshots import SnapshotQueue,_json
from pytorch_lightning import Trainer,Callback
from pytorch_lightning.callbacks import ModelCheckpoint
from pytorch_lightning.loggers import CSVLogger

ROOT=Path(__file__).parent
RUN=os.environ.get('TSI_INTENT_RUN','intent-contrast-joint-20261102-1')
if not re.fullmatch(r'intent-contrast-joint-\d{8}-\d+',RUN):raise ValueError('Invalid local training run name')
OUT=ROOT/'tsi_rebuild_20261028/runs'/RUN
IDENTITY='Cześć! Nazywam się TSI.'

def bank():
    rows={r['source']:r for r in f.varied_examples() if r['kind']=='dialogue_training'}
    return list(rows.values())

def protected():
    from train_dialogue_reading_20261102 import probes
    return [probes()[i] for i in (0,1,2,3,6,7,14)]

def unseen():
    return [dict(source='U: '+question+'\nA:',answer=answer,kind='unseen_intent_paraphrase') for question,answer in [
        ('Powiedz, kto do mnie mówi?',IDENTITY),
        ('Jak mam się nauczyć znaczenia nowego wyrazu?','Poznaj jego znaczenie i użyj go w kilku zdaniach.'),
        ('Zamierzam napisać opowiadanie. Jak zacząć?','Wybierz bohatera, jego cel i przeszkodę.'),
        ('Nie podałem, o której zaczyna się spotkanie. Wiesz, o której?','Nie znam godziny spotkania. Podaj ją, proszę.')]]

def assess(model,cases):
    generated=generate(model,[r['source'] for r in cases],max_tokens=112)
    rows=[{**r,**out,'exact':out['text']==r['answer']} for r,out in zip(cases,generated)]
    return dict(exact=sum(r['exact'] for r in rows),total=len(rows),outputs=rows,references_sent_to_generation=False)

def sentence_scores(model,rows):
    source,prefix,target=pack(rows,next(model.parameters()).device)
    lp=logits(model,source,prefix).log_softmax(-1)
    selected=lp.gather(-1,target.clamp_min(0).unsqueeze(-1)).squeeze(-1)
    valid=target!=-100
    return (selected*valid).sum(1)/valid.sum(1).clamp_min(1)

class Student(f.Student):
    def __init__(self,parent):
        super().__init__(parent);self.intent_rows=bank();self.rehearsal=protected();self.priority=[]
        self.all_answers=sorted({r['answer'] for r in self.intent_rows})
    def configure_optimizers(self):
        optimizer=super().configure_optimizers();groups=[]
        for group in optimizer.param_groups:
            rates={}
            for name,param in zip(group['parameter_names'],group['params']):
                rate=1e-4 if name.startswith('dialogue_output.') else 5e-5 if name.startswith(('decoder.','dialogue_copy_gate.')) else 5e-6
                rates.setdefault(rate,[]).append((name,param))
            for rate,entries in rates.items():groups.append({**group,'lr':rate,'params':[p for _,p in entries],'parameter_names':[n for n,_ in entries]})
        optimizer.param_groups=groups;return optimizer
    def training_step(self,batch,batch_idx):
        self.step_started=time.perf_counter()
        # Identity is the concrete observed confusion; rotate other acts too.
        identity=[r for r in self.intent_rows if r['answer']==IDENTITY]
        correct=[self.rng.choice(identity),self.rng.choice(self.intent_rows)]
        wrong=[dict(r,answer=self.rng.choice([a for a in self.all_answers if a!=r['answer']])) for r in correct]
        score=sentence_scores(self.model,correct+wrong)
        contrast=F.softplus(.2+score[2:]-score[:2]).mean()
        old=self.priority[:1] or [self.rng.choice(self.rehearsal)]
        old += [self.rng.choice([r for r in f.examples() if r['kind']=='repetition'])]
        language=f.aligned_loss(self.model,correct+old)
        retention=training_loss(self.model,relation_pairs(self.rng,4),self.rng,self.data)
        total=language+contrast+3*retention
        self.losses.append(float(total.detach()))
        self.log_dict(dict(train_loss=total,language_loss=language,intent_contrast=contrast,retention_loss=retention),on_step=True,batch_size=4)
        return total

class Guard(Callback):
    def __init__(self,before):
        self.expected={r['source']:r for r in before['outputs']};self.accepted={r['source'] for r in before['outputs'] if r['exact']}
        self.previous_lost=set();self.pending={}
    def on_train_batch_end(self,trainer,module,outputs,batch,batch_idx):
        cases=protected();index=(trainer.global_step-1)%5
        # Both identity wordings plus one rotating source response: 3 short
        # checks each update, not a full examination after every new example.
        selected=[cases[3],cases[5],cases[[0,1,2,4,6][index]]]
        if self.pending:
            pending=next(iter(self.pending))
            if pending not in {r['source'] for r in selected}:selected[-1]=self.expected[pending]
        current=assess(module.model,selected)
        lost={r['source'] for r in current['outputs'] if not r['exact'] and r['source'] in self.accepted}
        self.accepted.update(r['source'] for r in current['outputs'] if r['exact'])
        for result in current['outputs']:
            if result['exact']:self.pending.pop(result['source'],None)
        for source in lost:self.pending[source]=self.expected[source]
        module.priority=[dict(source=s,answer=r['answer'],kind='explicit_retention_rehearsal') for s,r in self.pending.items()]
        _json(OUT/'live-answers.json',dict(updates=trainer.global_step,**current,lost=list(lost)))
        with (OUT/'step-answers.jsonl').open('a',encoding='utf-8') as stream:stream.write(json.dumps(dict(update=trainer.global_step,**current,lost=list(lost)),ensure_ascii=False)+'\n')
        print(json.dumps(dict(event='per_update_answers',update=trainer.global_step,exact=current['exact'],total=3,lost=len(lost),answers=[r['text'] for r in current['outputs']]),ensure_ascii=False),flush=True)
        module.train()
        if lost&self.previous_lost or (OUT/'STOP').exists():trainer.should_stop=True
        self.previous_lost=lost

def main():
    torch.set_num_threads(2)
    if (ROOT/'dialogue-reading-training-20261102.lock').exists():raise RuntimeError('Reading trainer lock exists; refusing a second writer')
    lock=ROOT/'intent-contrast-training-20261102.lock'
    with lock.open('x') as handle:
        handle.write(str(os.getpid()));handle.flush()
        try:
            parent_run=head_run();parent=SnapshotQueue(ROOT/'tsi_rebuild_20261028/runs'/parent_run/'snapshots').load()
            OUT.mkdir();_json(OUT/'process.json',dict(pid=os.getpid(),parent_run=parent_run,parent_step=parent['step']))
            f.ALIGNMENT=True;f.GATE_SUPERVISION=True;f.REPLAY_THREE=False;f.VARIED=False;f.COMPOUND=False
            module=Student(parent);module.report_root=OUT
            before=assess(module.model,protected());before_unseen=assess(module.model,unseen());reading=evaluate(module.model)
            _json(OUT/'baseline.json',dict(protected=before,unseen=before_unseen,reading=reading))
            _json(OUT/'curriculum.json',dict(intent_examples=bank(),rehearsal=protected(),unseen=unseen(),negatives='other intent answers; training only'))
            _json(OUT/'status.json',dict(state='training',pid=os.getpid(),parent_step=parent['step']))
            module.train()
            engine=Trainer(accelerator='auto',devices=1,max_steps=24,max_epochs=-1,max_time='00:00:06:00',
                callbacks=[ModelCheckpoint(dirpath=OUT/'checkpoints',save_last=True,save_top_k=0,every_n_train_steps=5),Guard(before)],
                logger=CSVLogger(str(OUT),name='metrics'),enable_progress_bar=False,enable_model_summary=False,
                gradient_clip_val=1.,log_every_n_steps=1,num_sanity_val_steps=0)
            engine.fit(module,train_dataloaders=loader(24));engine.save_checkpoint(OUT/'checkpoints/final.ckpt')
            after=assess(module.model,protected());after_unseen=assess(module.model,unseen())
            from train_dialogue_reading_20261102 import answers
            full=answers(module.model);retained=evaluate(module.model)
            result=dict(before=before,after=after,before_unseen=before_unseen,after_unseen=after_unseen,full=full,reading=retained,updates=engine.global_step,runtime_weights_replaced=False)
            _json(OUT/'assessment.json',result)
            payload=export(module,engine,parent_run,OUT);advance(RUN,parent_run)
            _json(OUT/'status.json',dict(state='finished',step=payload['step'],protected_before=before['exact'],protected_after=after['exact'],protected_total=after['total'],unseen_after=after_unseen['exact'],unseen_total=after_unseen['total'],full=full['exact'],full_total=full['total']))
            print(json.dumps(dict(event='finished',protected_before=before['exact'],protected_after=after['exact'],unseen_after=after_unseen['exact'],full=full['exact']),ensure_ascii=False),flush=True)
        finally:
            handle.close();lock.unlink(missing_ok=True)

if __name__=='__main__':main()
