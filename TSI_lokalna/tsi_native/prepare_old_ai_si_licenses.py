import json,urllib.request,zipfile
from pathlib import Path
out=Path(__file__).resolve().parent/'old-ai-si-public-archive-20261027'
models={
'Bielik-1.5B-v3.0-Instruct-GGUF':'speakleash/Bielik-1.5B-v3.0-Instruct-GGUF',
'Qwen3-4B-Instruct-2507-GGUF':'lmstudio-community/Qwen3-4B-Instruct-2507-GGUF',
'Qwen3-Embedding-0.6B-GGUF':'Qwen/Qwen3-Embedding-0.6B-GGUF',
'Qwen3-Reranker-0.6B':'Qwen/Qwen3-Reranker-0.6B',
'Qwen3-VL-2B-Instruct-GGUF':'Qwen/Qwen3-VL-2B-Instruct-GGUF',
'faster-whisper-small':'Systran/faster-whisper-small',
'opus-mt-pl-en':'Helsinki-NLP/opus-mt-pl-en'}
notices=['# Pochodzenie i licencje modeli bazowych','','Modele poniżej należą do ich autorów. Są historycznymi zależnościami starego AI-SI; nie są obecnym modelem TSI.','']
records=[]
for name,repo in models.items():
    request=urllib.request.Request('https://huggingface.co/api/models/'+repo,headers={'User-Agent':'AI-SI-archive-license-notices'})
    with urllib.request.urlopen(request,timeout=30) as response:meta=json.load(response)
    license=meta.get('cardData',{}).get('license')
    license_repo=repo
    if not license:
        upstream={'lmstudio-community/Qwen3-4B-Instruct-2507-GGUF':'Qwen/Qwen3-4B-Instruct-2507',
                  'Qwen/Qwen3-Embedding-0.6B-GGUF':'Qwen/Qwen3-Embedding-0.6B',
                  'Qwen/Qwen3-VL-2B-Instruct-GGUF':'Qwen/Qwen3-VL-2B-Instruct'}
        license_repo=upstream.get(repo,repo)
        if license_repo!=repo:
            with urllib.request.urlopen('https://huggingface.co/api/models/'+license_repo,timeout=30) as response:base=json.load(response)
            license=base.get('cardData',{}).get('license')
    assert license in ('apache-2.0','mit','cc-by-4.0'),(repo,license)
    records.append(dict(directory=name,repository=repo,license=license,license_source='https://huggingface.co/'+license_repo))
    notices.append('- **'+name+'** — ['+repo+'](https://huggingface.co/'+repo+'), licencja: '+license+'.')
    print(repo,license,flush=True)
urls={'apache-2.0':'https://www.apache.org/licenses/LICENSE-2.0.txt',
      'mit':'https://raw.githubusercontent.com/openai/whisper/main/LICENSE',
      'cc-by-4.0':'https://creativecommons.org/licenses/by/4.0/legalcode.txt'}
with zipfile.ZipFile(out/'LICENSES.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
    z.writestr('MODEL-SOURCES.json',json.dumps(records,ensure_ascii=False,indent=2))
    for license in sorted({r['license'] for r in records}):
        with urllib.request.urlopen(urls[license],timeout=30) as response:text=response.read()
        z.writestr(license+'.txt',text)
(out/'MODEL-NOTICES.md').write_text('\n'.join(notices)+'\n',encoding='utf-8')
print('License/source notices ready.',flush=True)
