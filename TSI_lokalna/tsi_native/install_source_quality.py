from pathlib import Path
import shutil,datetime,ast,json,sys
root=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/training/web_learning_loop')))
source=root/'web_learning_loop.py'
s=source.read_text(encoding='utf-8')
if 'from source_quality import' in s:raise SystemExit('Already installed')
backup=root/'snapshots'/('source-quality-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S'));backup.mkdir(parents=True)
shutil.copy2(source,backup/source.name)
for name in ('web_rows.json','memory.json'):
 if (root/name).exists():shutil.copy2(root/name,backup/name)
(root/'STOP').write_text('Stop before source quality upgrade; accepted weights preserved.',encoding='utf-8')
shutil.copy2(Path(__file__).with_name('source_quality.py'),root/'source_quality.py')
s=s.replace('P=Path(__file__).resolve().parent','P=Path(__file__).resolve().parent\nfrom source_quality import definition, audit_rows')
s=s.replace("'prop':'extracts|info|revisions'","'prop':'extracts|info|revisions|pageprops'")
s=s.replace("return {'title':page['title'],'text':text,", "return {'pageprops':page.get('pageprops',{}),'title':page['title'],'text':text,")
s=s.replace("sentence=re.split(r'(?<=[.!?])\\s+',source['text'])[0]", "sentence=definition(source)")
# Exact literal fallback independent of regex escaping.
lines=s.splitlines()
for i,line in enumerate(lines):
 if 'sentence=re.split(' in line:lines[i]=line[:len(line)-len(line.lstrip())]+'sentence=definition(source)'
s='\n'.join(lines)+'\n'
needle="    seen={r['source_sha256'] for r in web};start=time.monotonic();cycle=0"
replacement="""    web,rejected=audit_rows(web)
    rejected_prompts={r['row']['prompt'] for r in rejected}
    memory={p:a for p,a in memory.items() if p not in rejected_prompts}
    if rejected:
        write(P/'sources'/'quarantine-quality.json',rejected)
        event('source_quality',rejected=len(rejected),message='Wadliwe przyklady wylaczone z treningu i powtorek; stare wagi zachowane.')
    write(dataset,web);write(P/'memory.json',memory)
    seen={r['source_sha256'] for r in web};start=time.monotonic();cycle=0"""
assert needle in s;s=s.replace(needle,replacement)
assert 'sentence=definition(source)' in s
ast.parse(s)
source.write_text(s,encoding='utf-8')
print(json.dumps({'installed':True,'backup':str(backup),'stop_requested':True,'weights_changed':False}))
