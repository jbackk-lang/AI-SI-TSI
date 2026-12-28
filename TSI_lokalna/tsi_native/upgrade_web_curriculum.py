from pathlib import Path
import ast,shutil,datetime,json
root=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/training/web_learning_loop')));p=root/'web_learning_loop.py';s=p.read_text(encoding='utf-8')
if 'from source_curriculum import curriculum' in s:raise SystemExit('Already upgraded')
backup=root/'snapshots'/('before-source-curriculum-v2-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S'));backup.mkdir(parents=True);shutil.copy2(p,backup/p.name);shutil.copy2(root/'config.json',backup/'config.json')
shutil.copy2(Path(__file__).with_name('source_curriculum.py'),root/'source_curriculum.py')
s=s.replace('from memory_guard import inspect_memory','from memory_guard import inspect_memory\nfrom source_curriculum import curriculum')
s=s.replace("'source_title':title,'source_url'", "'source_title':title,'source_page':source['title'],'source_url'")
s=s.replace('        rows=data+active_web',"""        splits,source_partition=curriculum(active_web,memory)
        write(P/'source-partition.json',source_partition)
        if not splits['dev'] or not splits['test']:
            event('controls_missing',message='Brak osobnych zrodel kontrolnych. Nie uruchamiam treningu.',train_sources=source_partition['train_sources'],dev_sources=source_partition['dev_sources'],test_sources=source_partition['test_sources'])
            if args.once:break
            continue
        rows=data+splits['train']""")
s=s.replace("        before=responses([valid[i] for i in focus]);score=", "        dev_before=responses(splits['dev'])\n        dev_score=sum(r['error'] for r in dev_before)/len(dev_before)\n        before=responses([valid[i] for i in focus]);score=")
s=s.replace("        result=controller.finish(newscore,constraints_ok=guard and not (P/'STOP').exists())", "        dev_after=responses(splits['dev'])\n        dev_after_score=sum(r['error'] for r in dev_after)/len(dev_after)\n        result=controller.finish(newscore,constraints_ok=guard and dev_after_score<=dev_score and not (P/'STOP').exists())")
s=s.replace("report={'cycle':cycle,'memory_check':memory_check,", "report={'cycle':cycle,'source_partition':source_partition,'dev_before':dev_before,'dev_after':dev_after,'dev_before_score':dev_score,'dev_after_score':dev_after_score,'memory_check':memory_check,")
s=s.replace("    event('stopped',cycles=cycle,accepted_checkpoint_exists=(P/'accepted.pt').exists())", "    if 'splits' in locals() and splits['test']:\n        write(P/'held-source-test.json',{'selection_used':False,'outputs':responses(splits['test']),'source_partition':source_partition})\n    event('stopped',cycles=cycle,accepted_checkpoint_exists=(P/'accepted.pt').exists())")
ast.parse(s);p.write_text(s,encoding='utf-8')
cfg=json.loads((root/'config.json').read_text(encoding='utf-8'));cfg['curriculum_version']=2;cfg['internet_enabled']=True;cfg['max_cycles']=8;cfg['max_hours']=1;cfg['steps_per_cycle']=10
(root/'config.json').write_text(json.dumps(cfg,ensure_ascii=False,indent=2),encoding='utf-8')
print('V2 installed: source split, paraphrases, development guard, final held-source check, strict memory guard; weights unchanged')
