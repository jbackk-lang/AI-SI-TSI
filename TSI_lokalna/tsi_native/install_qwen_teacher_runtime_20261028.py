"""Install an isolated official CPU runtime for the restored language teacher."""
import hashlib,json,zipfile
from pathlib import Path
import requests
W=Path(__file__).resolve().parent
TAG='b11946';NAME=f'llama-{TAG}-bin-win-cpu-x64.zip'
OUT=W/'teachers/runtime'/TAG;OUT.mkdir(parents=True,exist_ok=True)
release=requests.get('https://api.github.com/repos/ggml-org/llama.cpp/releases/tags/'+TAG,timeout=30)
release.raise_for_status();data=release.json();asset=next(a for a in data['assets'] if a['name']==NAME)
path=OUT/NAME
response=requests.get(asset['browser_download_url'],timeout=(30,120));response.raise_for_status()
payload=response.content;digest=hashlib.sha256(payload).hexdigest()
assert len(payload)==asset['size']
if asset.get('digest'):assert asset['digest']=='sha256:'+digest
path.write_bytes(payload)
with zipfile.ZipFile(path) as archive:
    for info in archive.infolist():
        if not (OUT/info.filename).resolve().is_relative_to(OUT.resolve()):raise ValueError('Unsafe runtime archive path')
    archive.extractall(OUT)
proof=dict(version=TAG,source=data['html_url'],zip_sha256=digest,upstream_digest=asset.get('digest'),
           executables=[str(p.relative_to(OUT)) for p in OUT.rglob('llama-server.exe')],
           cpu_variants=[p.name for p in OUT.rglob('ggml-cpu*.dll')])
(OUT/'provenance.json').write_text(json.dumps(proof,indent=2),encoding='utf-8')
print(json.dumps(proof),flush=True)
