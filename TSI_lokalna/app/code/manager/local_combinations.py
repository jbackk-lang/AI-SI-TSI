"""Secondary diagnostic separating new composition from new operators."""
from local_scope import *

def prepare():
 forms=[('chcę {x}','nie chcę {x}'),('proszę o {x}','proszę pominąć {x}'),('potrzebuję {x}','nie potrzebuję {x}'),('{x} pokaż','{x} pomiń'),('uwzględnij {x}','wyklucz {x}'),('{x} uwzględnij','{x} wyklucz')]
 rows=[]
 for a,(ap,an) in enumerate(forms):
  for b,(bp,bn) in enumerate(forms):
   if a==b:continue
   for s,p in [('pierwiastki równania','wykres funkcji'),('wartości x','rysunek funkcji')]:
    for y in range(3):
     one=(ap if y!=2 else an).format(x=s);two=(bp if y!=0 else bn).format(x=p)
     for reverse in (False,True):rows.append(dict(text=(two+' ; '+one) if reverse else (one+' ; '+two),label=y))
 protocol=json.loads((RUN/'protocol.json').read_text(encoding='utf-8'))
 assert not {r['text'] for r in rows}&{r['text'] for r in protocol['data']['train']}
 save_json(RUN/'combination_diagnostic.json',dict(rows=rows,scope='Secondary diagnostic preregistered while original training runs; no selection on it. Combines known operator families across clauses. No claim of fresh vocabulary or broad independence from historical studies.'))

def check():
 torch.set_num_threads(1)
 rows=json.loads((RUN/'combination_diagnostic.json').read_text(encoding='utf-8'))['rows']
 enc=FrozenFeatures(TSISystem().reasoning.base.model);teacher=TaskRouter(256)
 teacher.load_state_dict(torch.load(HERE/'compositional_consolidation_artifacts/candidate.pt',weights_only=True)['weights']);teacher.eval()
 results={'parent':evaluate(teacher,enc,rows)}
 for mode in ['no_token_supervision','token_supervision']:
  m=LocalScope(teacher);m.load_state_dict(torch.load(RUN/(mode+'.pt'),weights_only=True)['weights']);m.eval()
  r=evaluate(m,enc,rows);r['lost']=sum(a['correct'] and not b['correct'] for a,b in zip(results['parent']['rows'],r['rows']));results[mode]=r
 save_json(DEST/'combination_diagnostic.json',results)
 with (DEST/'WYNIKI.md').open('a',encoding='utf-8') as f:
  f.write('\nDodatkowa diagnostyka nowych połączeń znanych operatorów (bez wyboru modelu na jej wynikach):\n\n')
  for k,r in results.items():f.write(f"- {k}: {r['correct']}/{r['n']}; utracone wcześniej poprawne: {r.get('lost',0)}.\n")
 print(json.dumps({k:{z:r[z] for z in ['correct','n']} for k,r in results.items()}))

if __name__=='__main__':
 if sys.argv[-1]=='prepare':prepare()
 else:check()
