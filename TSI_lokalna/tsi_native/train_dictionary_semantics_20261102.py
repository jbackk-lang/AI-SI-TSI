"""One joint adaptation of real dictionary meanings, preserving the lineage."""
import json,os,re
from pathlib import Path
import torch
from torch.nn import functional as F
import train_intent_contrast_20261102 as base
from check_dictionary_semantics_20261102 import upgrade
from train_lightning_tsi_20261101 import evaluate,export,loader
from tsi_rebuild_20261028.learning_head import head_run,advance
from tsi_rebuild_20261028.snapshots import SnapshotQueue,_json
from pytorch_lightning import Trainer
from pytorch_lightning.callbacks import ModelCheckpoint
from pytorch_lightning.loggers import CSVLogger
from dialogue_generator_20261101 import pack,logits
from context_training_objective_20261101 import training_loss
from field_relation_curriculum_20261101 import relation_pairs
import time
ROOT=Path(__file__).parent
RUN=os.environ.get('TSI_SEMANTIC_RUN','dictionary-semantics-joint-20261102-1')
if not re.fullmatch(r'dictionary-semantics-joint-\d{8}-\d+',RUN):raise ValueError('Invalid semantic run name')
OUT=ROOT/'tsi_rebuild_20261028/runs'/RUN
PREFIX_WEIGHT=float(os.environ.get('TSI_SEMANTIC_PREFIX_WEIGHT','0'))
REPRESENTATION_WEIGHT=float(os.environ.get('TSI_SEMANTIC_REPRESENTATION_WEIGHT','0'))
ALL_INTENTS=os.environ.get('TSI_SEMANTIC_ALL_INTENTS','0')=='1'
HARD_TOKEN_WEIGHT=float(os.environ.get('TSI_SEMANTIC_HARD_TOKEN_WEIGHT','0'))
ALL_REHEARSAL=os.environ.get('TSI_SEMANTIC_ALL_REHEARSAL','0')=='1'
if not 0<=HARD_TOKEN_WEIGHT<=2:raise ValueError('Hard-token weight out of bounds')
STEPS=int(os.environ.get('TSI_SEMANTIC_STEPS','24'))
MINUTES=int(os.environ.get('TSI_SEMANTIC_MINUTES','6'))
if not 0<=PREFIX_WEIGHT<=3 or not 0<=REPRESENTATION_WEIGHT<=2 or not 1<=STEPS<=240 or not 1<=MINUTES<=30:raise ValueError('Training block settings out of bounds')

def known_intents():
    rows={}
    for row in base.bank():rows.setdefault(row['answer'],row)
    return list(rows.values())

class Student(base.Student):
    def __init__(self,parent):
        super().__init__(parent)
        groups=[
          (('Podaj swoje imię.','Przedstaw siebie.','Jak brzmi twoja nazwa?'),base.IDENTITY),
          (('Jak przyswoić nowe słowo?','Jak poznać znaczenie wyrazu?','Doradź, jak zapamiętywać słownictwo.'),'Poznaj jego znaczenie i użyj go w kilku zdaniach.'),
          (('Jak zabrać się do pisania historii?','Potrzebuję wskazówki przy tworzeniu opowieści.'),'Wybierz bohatera, jego cel i przeszkodę.'),
          (('Doceniam twoją pomoc.','Dziękuję za objaśnienie.'),'Proszę bardzo. Możemy przejść do następnego zadania.'),
          (('Nie znam godziny zebrania. Czy ją znasz?','Brakuje godziny rozpoczęcia spotkania. Podasz ją?'),'Nie znam godziny spotkania. Podaj ją, proszę.'),
          (('Potrzebuję wyjaśnienia polecenia.','Nie rozumiem treści zadania.'),'Pokaż treść zadania. Wyjaśnimy je krok po kroku.')]
        for questions,answer in groups:
            self.intent_rows += [dict(source='U: '+q+'\nA:',answer=answer,kind='semantic_training_paraphrase') for q in questions]
        self.all_answers=sorted({r['answer'] for r in self.intent_rows})
        from variant_curriculum_20261103 import VariantCurriculum
        self.variants=VariantCurriculum(self.intent_rows,self.rng,parent.get('semantic_variant_sampler'))
        sampler=parent.get('semantic_intent_sampler',{})
        self.intent_order=list(sampler.get('order',[])) if sampler.get('classes')==self.all_answers else []
        self.intent_cursor=sampler.get('cursor',0) if self.intent_order else 0
        self.intent_counts={answer:0 for answer in self.all_answers}
        self.last_intents=[]
    def configure_optimizers(self):
        optimizer=super().configure_optimizers();groups=[]
        for group in optimizer.param_groups:
            selected={}
            for name,param in zip(group['parameter_names'],group['params']):
                rate=5e-5 if name=='context_reader.semantic.weight' else group['lr']
                selected.setdefault(rate,[]).append((name,param))
            for rate,entries in selected.items():groups.append({**group,'lr':rate,'params':[p for _,p in entries],'parameter_names':[n for n,_ in entries]})
        optimizer.param_groups=groups;return optimizer
    def next_intent(self):
        if self.intent_cursor>=len(self.intent_order):
            self.intent_order=list(range(len(self.all_answers)));self.rng.shuffle(self.intent_order);self.intent_cursor=0
        answer=self.all_answers[self.intent_order[self.intent_cursor]];self.intent_cursor+=1
        self.intent_counts[answer]+=1
        return self.variants.next(answer)
    def training_step(self,batch,batch_idx):
        self.step_started=time.perf_counter()
        if ALL_INTENTS:
            correct=[]
            for answer in self.all_answers:
                correct.append(self.variants.next(answer));self.intent_counts[answer]+=1
            self.rng.shuffle(correct)
            self.intent_order=list(range(len(self.all_answers)));self.intent_cursor=len(self.all_answers)
        else:correct=[self.next_intent(),self.next_intent()]
        self.last_intents=correct
        wrong=[dict(r,answer=self.rng.choice([a for a in self.all_answers if a!=r['answer']])) for r in correct]
        source,prefix,target=pack(correct+wrong,next(self.model.parameters()).device)
        lp=logits(self.model,source,prefix).log_softmax(-1)
        selected=lp.gather(-1,target.clamp_min(0).unsqueeze(-1)).squeeze(-1)
        valid=target!=-100
        score=(selected*valid).sum(1)/valid.sum(1).clamp_min(1)
        count=len(correct)
        contrast=F.softplus(.2+score[count:]-score[:count]).mean()
        prefix_loss=torch.stack([-selected[i,:len(row['answer'].split()[0].encode('utf-8'))].mean() for i,row in enumerate(correct)]).mean()
        old=list(self.rehearsal) if ALL_REHEARSAL else self.priority[:1] or [self.rng.choice(self.rehearsal)]
        old += [self.rng.choice([r for r in base.f.examples() if r['kind']=='repetition'])]
        language=base.f.aligned_loss(self.model,correct+old)
        from hard_token_objective_20261103 import hard_token_loss
        hard=hard_token_loss(selected[:count],valid[:count]) if HARD_TOKEN_WEIGHT else language*0
        retention=training_loss(self.model,relation_pairs(self.rng,4),self.rng,self.data)
        representation=language*0
        if REPRESENTATION_WEIGHT:
            # Same-intent paraphrases teach the input representation. Their
            # answers never enter the encoder; labels exist only in this loss.
            paired=[]
            for item in correct:
                alternatives=[r for r in self.intent_rows if r['answer']==item['answer'] and r['source']!=item['source']]
                paired.extend((item,self.rng.choice(alternatives)))
            from dialogue_generator_20261101 import encode_dialogue
            wires,_,_=pack(paired,next(self.model.parameters()).device)
            memory,padding=encode_dialogue(self.model,wires)
            last=(~padding).sum(1)-1
            vectors=F.normalize(memory[torch.arange(len(wires),device=wires.device),last],dim=-1)
            similarities=(vectors@vectors.T)/.2
            similarities=similarities.masked_fill(torch.eye(len(paired),device=wires.device,dtype=torch.bool),-torch.inf)
            representation=F.cross_entropy(similarities,torch.tensor([i^1 for i in range(len(paired))],device=wires.device))
        total=language+contrast+3*retention+PREFIX_WEIGHT*prefix_loss+REPRESENTATION_WEIGHT*representation+HARD_TOKEN_WEIGHT*hard
        self.losses.append(float(total.detach()))
        self.log_dict(dict(train_loss=total,language_loss=language,intent_contrast=contrast,retention_loss=retention,answer_start_loss=prefix_loss,meaning_pair_loss=representation,hard_token_loss=hard),on_step=True,batch_size=len(correct)+len(old))
        return total
    def on_save_checkpoint(self,checkpoint):
        super().on_save_checkpoint(checkpoint)
        sampler=dict(classes=self.all_answers,order=self.intent_order,cursor=self.intent_cursor,policy='all_intents_each_update' if ALL_INTENTS else 'two_intents_round_robin')
        checkpoint['semantic_intent_sampler']=sampler;self.parent['semantic_intent_sampler']=sampler
        checkpoint['semantic_variant_sampler']=self.variants.export();self.parent['semantic_variant_sampler']=self.variants.export()
    def on_load_checkpoint(self,checkpoint):
        super().on_load_checkpoint(checkpoint)
        from variant_curriculum_20261103 import VariantCurriculum
        self.variants=VariantCurriculum(self.intent_rows,self.rng,checkpoint.get('semantic_variant_sampler'))
    def on_after_backward(self):
        super().on_after_backward()
        multiplier=self.model.config.get('ffn_capacity_multiplier',1)
        if multiplier>1 and self.global_step in (0,1):
            growth={}
            for name,layer in self.model.named_modules():
                if not hasattr(layer,'linear1') or not hasattr(layer,'linear2'):continue
                width=layer.linear1.out_features//multiplier
                incoming=layer.linear1.weight.grad;outgoing=layer.linear2.weight.grad
                if incoming is None or outgoing is None:continue
                growth[name]=dict(new_incoming_gradient=float(incoming[width:].norm()),new_outgoing_gradient=float(outgoing[:,width:].norm()))
            _json(OUT/('capacity-gradients-'+str(self.global_step)+'.json'),growth)
            if self.global_step==0 and (not growth or not any(r['new_outgoing_gradient']>0 for r in growth.values())):
                raise RuntimeError('New capacity does not receive a gradient')
        gradient=self.model.context_reader['semantic'].weight.grad
        if gradient is None or not torch.isfinite(gradient).all() or not torch.count_nonzero(gradient):raise RuntimeError('Definitions do not reach the training loss')
        if self.global_step==0:_json(OUT/'semantic-gradient.json',dict(norm=float(gradient.norm()),nonzero=int(torch.count_nonzero(gradient))))

class Guard(base.Guard):
    def __init__(self,before):
        super().__init__(before)
        self.accepted=set(self.expected)
        self.baseline_accepted={r['source'] for r in before['outputs'] if r['exact']}
        self.pending={r['source']:r for r in before['outputs'] if not r['exact']}
        self.streaks={};self.failures={}
    def on_train_batch_end(self,trainer,module,outputs,batch,batch_idx):
        cases=base.protected();sources=[r for r in cases if 'Co robi' in r['source'] or 'Jaką czynność' in r['source'] or 'Powtórz' in r['source']]
        third=self.pending[next(iter(self.pending))] if self.pending else sources[(trainer.global_step-1)%len(sources)]
        selected=module.last_intents+[third]
        if trainer.global_step%4==0:
            seen={row['source'] for row in selected}
            selected=selected+[row for row in cases if row['source'] not in seen]
        current=base.assess(module.model,selected);lost=[]
        for row in current['outputs']:
            key=row['source']
            if key not in self.expected:continue
            if row['exact']:
                self.failures[key]=0;self.streaks[key]=self.streaks.get(key,0)+1
                if self.streaks[key]>=3:self.pending.pop(key,None)
            else:
                self.streaks[key]=0;self.failures[key]=self.failures.get(key,0)+1
                self.pending[key]=self.expected[key];lost.append(key)
        module.priority=[dict(source=k,answer=r['answer'],kind='retention_rehearsal') for k,r in self.pending.items()]
        _json(OUT/'live-answers.json',dict(updates=trainer.global_step,**current,lost=lost,intent_counts=module.intent_counts))
        with (OUT/'step-answers.jsonl').open('a',encoding='utf-8') as stream:stream.write(json.dumps(dict(update=trainer.global_step,**current,lost=lost),ensure_ascii=False)+'\n')
        print(json.dumps(dict(event='balanced_answers',update=trainer.global_step,exact=current['exact'],total=current['total'],lost=len(lost),answers=[r['text'] for r in current['outputs']]),ensure_ascii=False),flush=True)
        module.train()
        if any(count>=4 for key,count in self.failures.items() if key in self.baseline_accepted) or (OUT/'STOP').exists():trainer.should_stop=True

def main():
    torch.set_num_threads(2)
    check=json.loads((ROOT/'DICTIONARY_SEMANTICS_CHECK_20261102.json').read_text(encoding='utf-8'))
    assert check['passed'] and check['new_semantic_channels']==132 and check['negation_distinguished']
    for name in ('intent-contrast-training-20261102.lock','dialogue-reading-training-20261102.lock'):
        if (ROOT/name).exists():raise RuntimeError('Another training lock exists')
    lock=ROOT/'dictionary-semantics-training-20261102.lock'
    with lock.open('x') as handle:
        handle.write(str(os.getpid()));handle.flush()
        try:
            parent_run=head_run();parent=SnapshotQueue(ROOT/'tsi_rebuild_20261028/runs'/parent_run/'snapshots').load()
            migrated,_=upgrade(parent)
            migrated['semantic_training_objective']=dict(prefix_weight=PREFIX_WEIGHT,representation_weight=REPRESENTATION_WEIGHT,hard_token_weight=HARD_TOKEN_WEIGHT,all_rehearsal=ALL_REHEARSAL,intents='all_simultaneously' if ALL_INTENTS else 'balanced_round_robin',steps=STEPS,minutes=MINUTES)
            OUT.mkdir();base.OUT=OUT
            _json(OUT/'process.json',dict(pid=os.getpid(),parent_run=parent_run,parent_step=parent['step']))
            _json(ROOT/'CIAGLY_TRENING_TSI.json',dict(status='dictionary_semantics_joint_training',current_run=RUN,
                training_pid=os.getpid(),parent_run=parent_run,parent_step=parent['step'],
                latest_training_pointer='tsi_rebuild_20261028/LEARNING_HEAD.json',production_weights_changed=False,
                next_action='Finish bounded semantic adaptation; inspect raw new paraphrases and preserved responses; do not duplicate the writer.'))
            base.f.ALIGNMENT=True;base.f.GATE_SUPERVISION=True;base.f.REPLAY_THREE=False;base.f.VARIED=False;base.f.COMPOUND=False
            module=Student(migrated);module.report_root=OUT
            before=base.assess(module.model,base.protected());before_unseen=base.assess(module.model,base.unseen());before_known=base.assess(module.model,known_intents());reading=evaluate(module.model)
            module.priority=[dict(source=r['source'],answer=r['answer'],kind='retention_rehearsal') for r in before['outputs'] if not r['exact']]
            _json(OUT/'baseline.json',dict(protected=before,unseen=before_unseen,known_intents=before_known,reading=reading))
            _json(OUT/'curriculum.json',dict(train=module.intent_rows,rehearsal=base.protected(),unseen=base.unseen(),feature_source='local_dictionary_glosses_not_answer_targets',variant_sampling='without replacement within each class; order and cursor checkpointed'))
            _json(OUT/'model-capacity.json',dict(parameters=sum(p.numel() for p in module.model.parameters()),ffn_multiplier=module.model.config.get('ffn_capacity_multiplier',1),width=module.model.config['width'],context=module.model.config['max_context']))
            module.train()
            engine=Trainer(accelerator='auto',devices=1,max_steps=STEPS,max_epochs=-1,max_time=f'00:00:{MINUTES:02}:00',
                callbacks=[ModelCheckpoint(dirpath=OUT/'checkpoints',save_last=True,save_top_k=0,every_n_train_steps=5),Guard(before)],
                logger=CSVLogger(str(OUT),name='metrics'),enable_progress_bar=False,enable_model_summary=False,
                gradient_clip_val=1.,log_every_n_steps=1,num_sanity_val_steps=0)
            engine.fit(module,train_dataloaders=loader(STEPS));engine.save_checkpoint(OUT/'checkpoints/final.ckpt')
            after=base.assess(module.model,base.protected());after_unseen=base.assess(module.model,base.unseen());after_known=base.assess(module.model,known_intents());retained=evaluate(module.model)
            weight=module.model.context_reader['semantic'].weight
            # Only this new input channel is ablated; the original 13 remain.
            from dialogue_generator_20261101 import pack,encode_dialogue
            source,_,_=pack([dict(source='U: Jak poznać znaczenie wyrazu?\nA:',answer='')],next(module.model.parameters()).device)
            module.model.eval()
            with torch.no_grad():
                normal=encode_dialogue(module.model,source)[0]
                repeated=encode_dialogue(module.model,source)[0]
                saved=weight.clone();weight.zero_();ablated=encode_dialogue(module.model,source)[0];weight.copy_(saved)
            effect=float((normal-ablated).abs().max())
            repeated_difference=float((normal-repeated).abs().max())
            if repeated_difference>1e-6:raise RuntimeError('Ablation confounded by nondeterministic repeated inference')
            report=dict(before=before,after=after,before_unseen=before_unseen,after_unseen=after_unseen,before_known_intents=before_known,after_known_intents=after_known,reading=retained,
                updates=engine.global_step,semantic_weight_norm=float(weight.detach().norm()),semantic_hidden_effect=effect,
                repeated_inference_difference=repeated_difference,dictionary_channel_trained=bool(effect>0),runtime_weights_replaced=False,
                intent_counts=module.intent_counts,intent_sampling='all eight intents each update' if ALL_INTENTS else 'equal classes; two intents each update; independent retention rehearsal',prefix_loss_weight=PREFIX_WEIGHT,representation_weight=REPRESENTATION_WEIGHT,hard_token_weight=HARD_TOKEN_WEIGHT,all_rehearsal=ALL_REHEARSAL)
            _json(OUT/'assessment.json',report)
            payload=export(module,engine,parent_run,OUT);advance(RUN,parent_run)
            _json(OUT/'status.json',dict(state='finished',step=payload['step'],protected_before=before['exact'],protected_after=after['exact'],unseen_after=after_unseen['exact'],semantic_hidden_effect=effect))
            print(json.dumps(dict(event='finished',protected_before=before['exact'],protected_after=after['exact'],unseen_after=after_unseen['exact'],effect=effect)),flush=True)
        except BaseException as error:
            saved=False
            if 'engine' in locals() and engine.global_step>0 and 'module' in locals():
                if all(torch.isfinite(p).all() for p in module.model.parameters()):
                    engine.save_checkpoint(OUT/'checkpoints/interrupted.ckpt')
                    payload=export(module,engine,parent_run,OUT)
                    if head_run()==parent_run:advance(RUN,parent_run)
                    saved=True
            if OUT.exists():_json(OUT/'status.json',dict(state='failed_requires_diagnosis',error=repr(error),latest_training_state_saved=saved))
            raise
        finally:handle.close();lock.unlink(missing_ok=True)
if __name__=='__main__':main()
