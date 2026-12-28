"""Native answers after balanced training: rehearsal and fresh conversations."""
import json,time,torch,argparse
from unified_conversation_runtime import load_variant,W
from unified_conversation import fresh_state
parser=argparse.ArgumentParser();parser.add_argument('--run',choices=['unified-conversation-20261024-v2','unified-conversation-20261024-v3','unified-conversation-20261024-v3-rehearsal','language-foundation-20261024-v1/run-2'],default='unified-conversation-20261024-v2')
parser.add_argument('--output-name',default='evaluation.json')
args=parser.parse_args();torch.set_num_threads(1)
if '/' in args.output_name or '\\' in args.output_name or not args.output_name.endswith('.json'):raise ValueError('Use a simple JSON filename')
variant,record=load_variant(run=args.run)
R=W/args.run
episodes=[dict(split='rehearsal',turns=['Cześć!','Mam ochotę pogadać.']),
    dict(split='fresh',turns=['Hej, znajdziesz chwilę na rozmowę o książkach?',
        'Chcę zacząć opowieść o liście znalezionym w szufladzie. Co proponujesz?']),
    dict(split='fresh',turns=['Najpierw zebranie miało godzinę 7, a po zmianie 11.',
        'Jaka jest teraz godzina tego zebrania?'])]
dataset_path=R/'generator-data.json'
if not dataset_path.exists():dataset_path=R.parent/'dataset.json'
train=json.loads(dataset_path.read_text(encoding='utf-8'))['train']
for episode in episodes:
    if episode['split']=='fresh':
        for text in episode['turns']:assert all('Użytkownik: '+text not in row['prompt'] for row in train)
rows=[]
for episode_index,episode in enumerate(episodes):
    state=fresh_state()
    for text in episode['turns']:
        started=time.monotonic();result,state=variant.reply(text,state,max_new_tokens=96)
        rows.append(dict(episode=episode_index,split=episode['split'],user=text,answer=result['answer'],
            seconds=round(time.monotonic()-started,3),response=result))
        (R/args.output_name).write_text(json.dumps(dict(provenance=record,rows=rows),ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(dict(split=episode['split'],user=text,answer=result['answer'],reader=result['unified_conversation']['reader']),ensure_ascii=False),flush=True)
print(json.dumps(dict(turns=len(rows),trained_turns=2,fresh_turns=4,default_deployed=False)),flush=True)
