from pathlib import Path
import json,re,subprocess,urllib.parse
W=Path(__file__).resolve().parent;P=W/'publish-readmes-20261023/AI-SI-TSI'
files=[name.replace('\\','/') for name in json.loads((W/'tsi-assessment-publication-files.json').read_text(encoding='utf-8'))]
(W/'tsi-assessment-publication-files.json').write_text(json.dumps(files,indent=2),encoding='utf-8')
assert len(files)==5 and all(Path(name).suffix in ('.md','.json') for name in files)
private=re.compile(r'(?i)(?:(?<![a-z0-9])[a-z]:[\\/]|file://|/Users/|/home/)')
for name in files:
    text=(P/name).read_text(encoding='utf-8')
    assert not private.search(text),name
    if name.endswith('.json'):json.loads(text)
readme=(P/'README.md').read_text(encoding='utf-8')
assert '**47/69**' in readme and '**48/48**' in readme and '**3/16**' in readme
assert '**F 0/19**' in readme
for url in re.findall(r'\]\(([^)]+)\)',readme):
    for prefix in ['https://github.com/jbackk-lang/AI-SI-TSI/blob/main/','https://raw.githubusercontent.com/jbackk-lang/AI-SI-TSI/main/']:
        if url.startswith(prefix):assert (P/urllib.parse.unquote(url[len(prefix):])).is_file(),url
assert not subprocess.check_output(['git','diff','--cached','--name-only'],cwd=P,text=True).strip()
print('Five documentation files validated; numbers and repository links match; no code, weights or private paths included.')
