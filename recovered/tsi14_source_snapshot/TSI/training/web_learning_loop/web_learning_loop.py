"""Local autonomous source-grounded learning. Downloaded text is never executed."""
from pathlib import Path
import argparse,json,time,random,hashlib,re,sys,urllib.request,urllib.parse,urllib.error,copy,os
P=Path(__file__).resolve().parent
from source_quality import definition, audit_rows
from memory_guard import inspect_memory
from source_curriculum import curriculum

def learning_replies(before,after,accepted):
    previous={r['prompt']:r for r in before}
    learned=[r for r in after if r['error']==0 and previous[r['prompt']]['error']>0] if accepted else []
    retained=after if accepted else before
    if learned:return learned,learned[:3],'Nauczyłem się odpowiadać na ćwiczenie:'
    improving=[r for r in after if r['error']<previous[r['prompt']]['error']] if accepted else []
    if improving:return [],improving[:3],'Jeszcze ćwiczę — tak teraz odpowiadam:'
    known=[r for r in retained if r['error']==0]
    if known:return [],known[:2],'Nie opanowałem nowego przykładu. Pamiętam poprzednie odpowiedzi:'
    return [],retained[:1],'Jeszcze nie opanowałem tego materiału. Moja zachowana odpowiedź:'
def write(path,value):
    temp=path.with_suffix(path.suffix+'.tmp');temp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8');temp.replace(path)
def event(kind,**kw):
    row={'time':time.strftime('%Y-%m-%d %H:%M:%S'),'event':kind,**kw}
    color=7
    if kind=='cycle_completed':
        improved=kw['accepted'] and kw['retained_score']<kw['before_score']-1e-8
        if improved:label='POLEPSZENIE — ZAPISANO WAGI';color=10
        elif not kw['accepted']:label='POGORSZENIE / UTRATA WCZEŚNIEJSZEJ ODPOWIEDZI — COFNIĘTO';color=12
        else:label='BEZ ZMIANY';color=14
        message=f'\n{"="*65}\n{label}\nRunda {kw["cycle"]} | błąd odpowiedzi: {kw["before_score"]:.3f} → {kw["observed_score"]:.3f}\nZachowany błąd: {kw["retained_score"]:.3f} (mniej = lepiej)\nOpanowane przykłady: {kw["mastered_before"]} → {kw["mastered_teaching_rows"]} | kroki powtórek: {kw["repair_steps"]}\n{"="*65}'
        message+='\nTSI: '+kw.get('reply_message','Brak nowej opanowanej odpowiedzi.')
        for example in kw.get('reply_examples',[]):
            message+='\n\nPytanie: '+example['prompt']+'\nTSI: '+example['generated']
        message+='\n'
    else:
        labels={'started':'NAUKA TSI URUCHOMIONA','fetch_ok':'POŁĄCZENIE Z INTERNETEM DZIAŁA','source_added':'POBRANO NOWY MATERIAŁ','source_unavailable':'ŹRÓDŁO POMINIĘTE','training_progress':'TRWA TRENING','rehearsal':'POWTÓRKI — NAPRAWA ZAPOMINANIA','stopped':'NAUKA ZATRZYMANA','interrupted':'PRZERWANO — WCZEŚNIEJSZE WAGI ZACHOWANE','error':'BŁĄD — WCZEŚNIEJSZE ZAPISY ZACHOWANE'}
        message=labels.get(kind,kind)+' | '+' | '.join(f'{k}: {v}' for k,v in kw.items())
        if kind=='error':color=12
        elif kind=='rehearsal':color=14
    try:
        import ctypes
        if sys.stdout.isatty():ctypes.windll.kernel32.SetConsoleTextAttribute(ctypes.windll.kernel32.GetStdHandle(-11),color)
    except Exception:pass
    print(message,flush=True)
    try:
        if sys.stdout.isatty():ctypes.windll.kernel32.SetConsoleTextAttribute(ctypes.windll.kernel32.GetStdHandle(-11),7)
    except Exception:pass
    with (P/'learning.log.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(row,ensure_ascii=False)+'\n')
def fetch(title):
    query={'action':'query','prop':'extracts|info|revisions|pageprops','explaintext':1,'exintro':1,'inprop':'url','rvprop':'ids','redirects':1,'titles':title,'format':'json'}
    url='https://pl.wikipedia.org/w/api.php?'+urllib.parse.urlencode(query)
    req=urllib.request.Request(url,headers={'User-Agent':'TSI-local-learning/1.0 (read-only educational source retrieval)','Accept-Encoding':'identity'})
    with urllib.request.urlopen(req,timeout=35) as r:
        if urllib.parse.urlparse(r.url).hostname!='pl.wikipedia.org':raise ValueError('Unexpected redirect host')
        body=r.read(1_000_001)
        if len(body)>1_000_000:raise ValueError('Response too large')
    page=next(iter(json.loads(body)['query']['pages'].values()))
    if 'missing' in page:raise ValueError('Page not found')
    text=re.sub(r'\s+',' ',page.get('extract','')).strip()
    if len(text)<80 or 'może oznaczać' in text[:200]:raise ValueError('Empty or ambiguous material')
    rev=page.get('revisions',[{}])[0].get('revid')
    return {'pageprops':page.get('pageprops',{}),'title':page['title'],'text':text,'url':page.get('fullurl',url),'revision':rev,'source_api':url,'sha256':hashlib.sha256(text.encode()).hexdigest(),'license':'Wikipedia text: CC BY-SA; retain source URL and revision. See https://pl.wikipedia.org/wiki/Wikipedia:Prawa_autorskie'}
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--fetch-only',action='store_true');ap.add_argument('--once',action='store_true');args=ap.parse_args()
    import msvcrt
    lock=(P/'learning.lock').open('a+b');lock.seek(0);lock.write(b'0');lock.flush();lock.seek(0)
    try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
    except OSError:raise SystemExit('Petla nauki jest juz uruchomiona.')
    from learning_versions import apply_pending
    pending=apply_pending(P)
    if pending:event('rollback_completed',**pending)
    cfg=json.loads((P/'config.json').read_text(encoding='utf-8'))
    (P/'STOP').unlink(missing_ok=True)
    (P/'sources').mkdir(exist_ok=True);(P/'snapshots').mkdir(exist_ok=True)
    event('started',pid=os.getpid(),fetch_only=args.fetch_only)
    if args.fetch_only:
        source=fetch(cfg['topics'][0]);write(P/'sources'/(source['sha256']+'.json'),source);event('fetch_ok',title=source['title'],revision=source['revision']);return
    root=Path(cfg['tsi_root']);sys.path.insert(0,str(root))
    import torch
    from torch.nn import functional as F
    from joint_core import restore_joint
    from dialogue_readout import DialogueReadout,hidden,answer
    from learning_controller import LearningController
    from learning_versions import ensure_history,record_version
    torch.set_num_threads(cfg.get('threads',2));torch.manual_seed(20261022);rng=random.Random()
    cp=torch.load(P/'base.pt',weights_only=True,map_location='cpu');model=restore_joint(cp)
    for param in model.parameters():param.requires_grad_(False)
    model.eval();tok=model._tokenizer
    bos,user,assistant,eos=[tok.token_to_id(s) for s in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
    checkpoint=P/'accepted.pt' if (P/'accepted.pt').exists() else P/'initial.pt'
    c=torch.load(checkpoint,weights_only=True,map_location='cpu')
    head=DialogueReadout(c['width'],c['vocab'],model.cores[1].base.output.weight);head.load_state_dict(c['weights'])
    data=json.loads((P/'curated.json').read_text(encoding='utf-8'))['train']
    memory=json.loads((P/'memory.json').read_text(encoding='utf-8')) if (P/'memory.json').exists() else {}
    dataset=P/'web_rows.json';web=json.loads(dataset.read_text(encoding='utf-8')) if dataset.exists() else []
    web,rejected=audit_rows(web)
    rejected_prompts={r['row']['prompt'] for r in rejected} | set(json.loads((P/'retired-source-prompts.json').read_text(encoding='utf-8')))
    memory={p:a for p,a in memory.items() if p not in rejected_prompts}
    if rejected:
        write(P/'sources'/'quarantine-quality.json',rejected)
        event('source_quality',rejected=len(rejected),message='Wadliwe przyklady wylaczone z treningu i powtorek; stare wagi zachowane.')
    write(dataset,web);write(P/'memory.json',memory)
    seen={r['source_sha256'] for r in web};start=time.monotonic();cycle=0
    def packed(row):
        prefix=[bos,user]+tok.encode(row['prompt']).ids+[assistant];target=tok.encode(row['answer']).ids+[eos];ids=prefix+target
        if len(ids)>model.config['context']:return None
        x=torch.tensor([ids[:-1]]);h=hidden(model,x,torch.tensor([len(prefix)]),torch.zeros_like(x))[0].detach().clone()
        return h,torch.tensor([-100]*(len(prefix)-1)+target)
    def loss(rows):
        n=max(len(y) for h,y in rows);x=torch.zeros(len(rows),n,c['width']);y=torch.full((len(rows),n),-100,dtype=torch.long)
        for i,(h,t) in enumerate(rows):x[i,:len(t)]=h;y[i,:len(t)]=t
        return F.cross_entropy(head(x).flatten(0,1),y.flatten(),ignore_index=-100)
    def distance(a,b):
        prev=list(range(len(b)+1))
        for i,x in enumerate(a,1):
            row=[i]
            for j,y in enumerate(b,1):row.append(min(row[-1]+1,prev[j]+1,prev[j-1]+(x!=y)))
            prev=row
        return prev[-1]/max(1,len(a),len(b))
    @torch.inference_mode()
    def responses(rows):
        head.eval();out=[]
        for r in rows:
            text=answer(model,head,r['prompt'],min(110,len(tok.encode(r['answer']).ids)+10))
            out.append({'prompt':r['prompt'],'answer':r['answer'],'generated':text,'error':distance(tok.encode(text).ids,tok.encode(r['answer']).ids)})
        return out
    while cycle<cfg.get('max_cycles',20) and time.monotonic()-start<cfg.get('max_hours',2)*3600 and not (P/'STOP').exists():
        cycle+=1
        # Fixed, editable source queue. No commands, code or dependencies from web pages.
        for title in (cfg['topics'] if cfg.get('internet_enabled',True) else []):
            if (P/'STOP').exists():break
            if sum(r.get('cycle_added')==cycle for r in web)>=cfg.get('new_pages_per_cycle',2):break
            try:
                source=fetch(title)
                if source['sha256'] in seen:continue
                sentence=definition(source)
                row={'prompt':f'Tekst źródłowy: {sentence}\nPytanie: Jak wyjaśniono pojęcie „{source["title"]}”?','answer':sentence,'kind':'web_source_reading','source_title':title,'source_page':source['title'],'source_url':source['url'],'source_revision':source['revision'],'source_sha256':source['sha256'],'cycle_added':cycle}
                if len(tok.encode(row['prompt']).ids)+len(tok.encode(row['answer']).ids)+4>model.config['context']:continue
                write(P/'sources'/(source['sha256']+'.json'),source);web.append(row);seen.add(source['sha256']);event('source_added',title=source['title'],revision=source['revision'])
            except (OSError,ValueError,KeyError,StopIteration) as e:event('source_unavailable',title=title,error=str(e)[:200])
            time.sleep(1)
        web=web[-cfg.get('max_web_rows',40):];write(dataset,web)
        if (P/'STOP').exists():break
        active_web=[r for r in web if cfg.get('internet_enabled',True) and r.get('source_title') in cfg['topics']]
        splits,source_partition=curriculum(active_web,memory,json.loads((P/'previously-trained-sources.json').read_text(encoding='utf-8')))
        write(P/'source-partition.json',source_partition)
        if not splits['dev'] or not splits['test']:
            event('controls_missing',message='Brak osobnych zrodel kontrolnych. Nie uruchamiam treningu.',train_sources=source_partition['train_sources'],dev_sources=source_partition['dev_sources'],test_sources=source_partition['test_sources'])
            if args.once:break
            continue
        rows=data+splits['train']
        existing={r['prompt'] for r in rows}
        # Switching a source off stops new learning from it; it does not erase memory.
        rows += [{'prompt':p,'answer':a,'kind':'memory_rehearsal'} for p,a in memory.items() if p not in existing]
        cache=[];valid=[]
        for r in rows:
            p=packed(r)
            if p is not None:cache.append(p);valid.append(r)
        focus=[i for i,r in enumerate(valid) if r['kind'] in ('authored_dialogue','web_source_reading','memory_rehearsal')]
        dev_before=responses(splits['dev'])
        dev_score=sum(r['error'] for r in dev_before)/len(dev_before)
        before=responses([valid[i] for i in focus]);score=sum(r['error'] for r in before)/len(before)
        for r in before:
            if r['error']==0:memory[r['prompt']]=r['answer']
        write(P/'memory.json',memory)
        ensure_history(P,memory)
        optimizer=torch.optim.AdamW(head.parameters(),lr=cfg.get('learning_rate',.00015),weight_decay=.01)
        controller=LearningController(head,optimizer,score,max_lr=cfg.get('learning_rate',.00015));controller.begin()
        difficult=sorted(range(len(focus)),key=lambda i:before[i]['error'],reverse=True)[:8];weak=[focus[i] for i in difficult]
        old=[i for i,r in enumerate(valid) if r['prompt'] in memory]
        for step in range(cfg.get('steps_per_cycle',40)):
            if (P/'STOP').exists():break
            batch=[cache[i] for i in rng.choices(weak,k=3)+rng.choices(old or focus,k=2)]+[rng.choice(cache)]
            head.train();v=loss(batch)
            if not torch.isfinite(v):raise RuntimeError('Nonfinite loss; accepted weights preserved')
            optimizer.zero_grad(set_to_none=True);v.backward();torch.nn.utils.clip_grad_norm_(head.parameters(),1,error_if_nonfinite=True);optimizer.step()
            if (step+1)%10==0:event('training_progress',krok=step+1,z=cfg.get('steps_per_cycle',40))
        after=responses([valid[i] for i in focus]);harmed=[focus[j] for j,r in enumerate(after) if r['prompt'] in memory and r['error']>0];repair=0
        if harmed:
            event('rehearsal',gubione_odpowiedzi=len(harmed),maks_krokow=cfg.get('repair_steps',20))
            for g in optimizer.param_groups:g['lr']*=.5
            for _ in range(cfg.get('repair_steps',20)):
                if (P/'STOP').exists():break
                head.train();v=loss([cache[i] for i in rng.choices(harmed,k=3)+rng.choices(weak,k=1)])
                optimizer.zero_grad(set_to_none=True);v.backward();torch.nn.utils.clip_grad_norm_(head.parameters(),1,error_if_nonfinite=True);optimizer.step();repair+=1
            after=responses([valid[i] for i in focus])
        newscore=sum(r['error'] for r in after)/len(after)
        memory_check=inspect_memory(after,memory)
        guard=memory_check['passed']
        dev_after=responses(splits['dev'])
        dev_after_score=sum(r['error'] for r in dev_after)/len(dev_after)
        result=controller.finish(newscore,constraints_ok=guard and dev_after_score<=dev_score and not (P/'STOP').exists())
        if result['accepted']:
            for r in after:
                if r['error']==0:memory[r['prompt']]=r['answer']
            torch.save({**c,'weights':head.state_dict(),'training_mode':'web_grounded_rehearsal','cycle':cycle},P/'accepted.tmp');(P/'accepted.tmp').replace(P/'accepted.pt');write(P/'memory.json',memory)
            record_version(P,memory,cycle)
        learned,replies,reply_message=learning_replies(before,after,result['accepted'])
        report={'cycle':cycle,'source_partition':source_partition,'dev_before':dev_before,'dev_after':dev_after,'dev_before_score':dev_score,'dev_after_score':dev_after_score,'memory_check':memory_check,**result,'before_score':score,'mastered_before':sum(r['error']==0 for r in before),'repair_steps':repair,'web_rows':len(web),'mastered_teaching_rows':len(memory),'newly_learned':learned,'reply_examples':replies,'reply_message':reply_message,'outputs_before':before,'outputs_after':after,'deployed':False}
        write(P/'status.json',report);event('cycle_completed',**{k:v for k,v in report.items() if k not in ('outputs_before','outputs_after')})
        write(P/f'cycle-{cycle:04d}.json',report)
        if args.once:break
        for _ in range(cfg.get('pause_seconds',15)):
            if (P/'STOP').exists():break
            time.sleep(1)
    if 'splits' in locals() and splits['test']:
        write(P/'held-source-test.json',{'selection_used':False,'outputs':responses(splits['test']),'source_partition':source_partition})
    event('stopped',cycles=cycle,accepted_checkpoint_exists=(P/'accepted.pt').exists())
if __name__=='__main__':
    import shutil
    try:main()
    except KeyboardInterrupt:event('interrupted',message='Zachowano ostatnie zaakceptowane wagi.')
    except Exception as e:
        event('error',error=str(e));raise
    finally:
        from learning_versions import apply_when_idle
        result=apply_when_idle(P)
        if result:event('rollback_completed',**result)
