from pathlib import Path
import json,urllib.request
W=Path(__file__).resolve().parent
rows=json.loads((W/'incubator-20261024-v1/preview/instances.json').read_text(encoding='utf-8'))
assert {r['port'] for r in rows}=={8870,8871}
for row in rows:
 base=f'http://127.0.0.1:{row["port"]}'
 request=urllib.request.Request(base+'/api/stop',data=json.dumps(dict(token=row['token'])).encode(),headers={'Content-Type':'application/json','Origin':base})
 urllib.request.urlopen(request,timeout=10).read()
print('Stopped only the two isolated test servers.')
