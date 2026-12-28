"""Compositional teaching data, source-frame separation and semantic-token weights."""
import json,hashlib,random,re,collections

def facts(row):
 if 'semantic_values' in row:return row['semantic_values']
 f=row.get('frame',[]);a=row['answer']
 if not f:return []
 if f[0]=='color':
  name=re.search(r'Plecak (.+?) jest',a)
  return [f[2]]+([name[1]] if name else [])
 if f[0]=='location':return [f[1],f[3]]
 if f[0]=='time':return [str(f[4])]
 return []

def augment(original,seed=20261023):
 out={s:[dict(r,semantic_values=facts(r),mode={'color':'attribute','location':'current_location','time':'current_time'}.get(r['frame'][0],'other')) for r in rows] for s,rows in original.items()}
 names={};colors=set();atomic={}
 for split,rows in original.items():
  seen=set()
  for r in rows:
   f=r['frame'];code=json.dumps(f,ensure_ascii=False)
   if f[0]=='color':
    name=re.search(r'Plecak (.+?) jest',r['answer']);names[f[1]]=name[1];colors.add(f[2]);atomic[(f[1],f[2])]=split
   if code in seen:continue
   seen.add(code)
   if f[0]=='location':
    _,obj,before,after=f
    out[split].append({'prompt':f'{obj} był {before}. Potem znalazł się {after}. Gdzie był na początku?','answer':f'{obj} był wcześniej {before}.','frame':f,'mode':'past_location','semantic_values':[obj,before]})
   elif f[0]=='time':
    _,event,day,a,b=f;gen={'Spotkanie':'spotkania','Zebranie':'zebrania','Narada':'narady'}[event]
    out[split].append({'prompt':f'Poprzedni termin {gen}: w {day} o {a}. Zmieniono godzinę na {b}. Jaką godzinę podano przed zmianą?','answer':f'Poprzednia godzina {gen} to {a}.','frame':f,'mode':'past_time','semantic_values':[str(a),gen]})
 palette=sorted(colors)
 for split,rows in original.items():
  done=set()
  for r in rows:
   f=r['frame']
   if f[0]!='color' or tuple(f) in done:continue
   done.add(tuple(f));_,name,color=f;gen=names[name]
   for check in (color,palette[(palette.index(color)+1)%len(palette)]):
    truth='Tak' if check==color else 'Nie'
    out[split].append({'prompt':f'{name} ma {color} plecak. Czy plecak {gen} jest {check}?','answer':f'{truth}. Plecak {gen} jest {color}.','frame':f,'mode':'truth_color','semantic_values':[truth,gen,color]})
 rng=random.Random(seed);people=sorted(names)
 for _ in range(2500):
  a,b=rng.sample(people,2);ca,cb=rng.sample(palette,2);owner=rng.choice([a,b]);color=ca if owner==a else cb
  frame=['two_colors',sorted([[a,ca],[b,cb]])];bucket=int(hashlib.sha256(json.dumps(frame,ensure_ascii=False).encode()).hexdigest()[:8],16)%10
  atom_splits={atomic[(a,ca)],atomic[(b,cb)]}
  split='test' if 'test' in atom_splits or bucket==9 else 'dev' if 'dev' in atom_splits or bucket==8 else 'train'
  text=f'{a} ma {ca} plecak, a {b} ma {cb} plecak.';gen=names[owner]
  out[split].extend([{'prompt':text+f' Jakiego koloru jest plecak {gen}?','answer':f'Plecak {gen} jest {color}.','frame':frame,'mode':'attribute_two_owners','semantic_values':[gen,color]}, {'prompt':text+f' Kto ma {color} plecak?','answer':f'{owner} ma {color} plecak.','frame':frame,'mode':'owner','semantic_values':[owner,color]}])
 for split in out:out[split]=list({r['prompt']:r for r in out[split]}.values())
 sets={s:{json.dumps(r['frame'],ensure_ascii=False) for r in rows} for s,rows in out.items()}
 assert not sets['train']&sets['dev'] and not sets['train']&sets['test']
 return out

def balanced(rows,n=3):
 groups=collections.defaultdict(list)
 for r in rows:groups[r.get('mode',r['frame'][0])].append(r)
 return [r for mode,rs in sorted(groups.items()) for r in rs[:n]]
