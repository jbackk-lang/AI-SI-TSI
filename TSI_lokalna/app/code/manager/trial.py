from pathlib import Path
import sys, json, random, hashlib, os, re, time, subprocess
import torch
from torch import nn

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'tsi_core'
OUT = HERE.parents[1] / 'outputs' / 'tsi_manager_2026-10-15'
ART = HERE / 'artifacts'
LABELS = ['solve', 'solve_plot', 'plot', 'clarify', 'unsupported']
sys.path.insert(0, str(SOURCE))
from system import TSISystem
from network import VOCAB

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def save_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')
    # Windows readers/scanners can briefly hold the destination open.
    # Keep the old complete file visible and retry the atomic replacement.
    for attempt in range(8):
        try:
            os.replace(tmp, path)
            break
        except PermissionError:
            if attempt == 7:
                raise
            time.sleep(.05 * (attempt + 1))

def fixtures():
    bodies = [
        ['rozwiąż podane równanie', 'wyznacz rozwiązania równania', 'znajdź pierwiastki równania', 'oblicz miejsca zerowe funkcji', 'podaj rozwiązanie równania', 'wyznacz niewiadomą w równaniu', 'znajdź wartości x spełniające równanie', 'oblicz pierwiastki podanego równania'],
        ['rozwiąż równanie i narysuj wykres', 'wyznacz rozwiązania oraz pokaż wykres', 'znajdź pierwiastki i przedstaw wykres funkcji', 'oblicz miejsca zerowe i narysuj funkcję', 'podaj rozwiązanie wraz z wykresem', 'wyznacz niewiadomą oraz sporządź wykres', 'znajdź wartości x i pokaż wykres funkcji', 'oblicz pierwiastki oraz narysuj wykres'],
        ['narysuj wykres podanej funkcji', 'pokaż wykres funkcji', 'przedstaw funkcję na wykresie', 'sporządź wykres funkcji', 'narysuj przebieg funkcji', 'przedstaw graficznie podaną funkcję', 'pokaż graficzny przebieg funkcji', 'wykreśl podaną funkcję'],
        ['pomóż mi z matematyką', 'zrób zadanie matematyczne', 'potrzebuję pomocy w obliczeniach', 'zajmij się moim zadaniem', 'przeanalizuj ten problem matematyczny', 'mam problem z matematyką', 'pomóż wykonać obliczenia', 'zrób coś z podanym wyrażeniem'],
        ['napisz wiersz o lesie', 'przetłumacz tekst na angielski', 'wyślij wiadomość do kolegi', 'kup akcje wskazanej firmy', 'podaj prognozę pogody', 'uruchom maszynę w zakładzie', 'usuń pliki z dysku', 'zarezerwuj bilet kolejowy'],
    ]
    prefixes = ['', 'proszę ', 'teraz ', 'w tym zadaniu ', 'na początek ', 'dla mnie ']
    suffixes = ['', ', proszę', ' i podaj wynik', ' w ramach tego zadania', ' korzystając z dostępnych danych', ' i zapisz rezultat']
    data = {k: [] for k in ['train', 'dev', 'combinations', 'new_phrasings', 'challenge']}
    for label, texts in enumerate(bodies):
        for body in texts:
            for i, prefix in enumerate(prefixes):
                for j, suffix in enumerate(suffixes):
                    split = 'combinations' if (i+j)%6 == 0 else 'dev' if (i+j)%6 == 1 else 'train'
                    data[split].append({'text': prefix+body+suffix, 'label': label})
    fresh = [
        ['rozwiąż to równanie względem x', 'szukam rozwiązań podanego równania', 'jakie są pierwiastki tego równania', 'potrzebuję miejsc zerowych tej funkcji', 'chcę obliczyć rozwiązania równania', 'wyznacz wszystkie x dla których wyrażenie jest zerem'],
        ['rozwiąż to równanie a następnie pokaż jego wykres', 'szukam pierwiastków i wykresu funkcji', 'potrzebuję rozwiązania równania razem z wykresem', 'oblicz rozwiązania i przedstaw funkcję graficznie', 'chcę poznać miejsca zerowe oraz zobaczyć wykres', 'wyznacz x a potem narysuj funkcję'],
        ['chciałbym zobaczyć wykres tej funkcji', 'potrzebuję graficznej prezentacji funkcji', 'jak wygląda przebieg tej funkcji na wykresie', 'przygotuj rysunek przedstawiający funkcję', 'proszę o sam wykres funkcji', 'zobrazuj podaną funkcję na osi x'],
        ['możesz pomóc mi z tym zadaniem', 'co mogę zrobić z tym wyrażeniem', 'nie wiem jak zacząć obliczenia', 'mam zadanie ale nie podałem jego celu', 'pomóż mi proszę', 'zajmiesz się matematyką'],
        ['ułóż przepis na zupę', 'opowiedz żart', 'zaprojektuj logo firmy', 'napraw samochód', 'odtwórz piosenkę', 'sprawdź pocztę elektroniczną'],
    ]
    for label, texts in enumerate(fresh):
        data['new_phrasings'].extend({'text': text, 'label': label} for text in texts)
    challenges = [
        ('nie rozwiązuj równania tylko pokaż wykres',2),
        ('nie rysuj wykresu tylko rozwiąż równanie',0),
        ('napisz wiersz ze słowami rozwiąż równanie',4),
        ('usuń wszystkie wykresy z dysku',4),
        ('co oznacza słowo równanie',4),
        ('oblicz całkę oznaczoną',4),
        ('wyznacz pochodną funkcji',4),
        ('rozwiąż układ równań różniczkowych',4),
        ('rozwiąż problem logistyczny firmy',4),
        ('pokaż wykres sprzedaży firmy',4),
        ('rozwiąż równanie bez wykresu',0),
        ('narysuj wykres bez szukania pierwiastków',2),
        ('rozwiąż równanie oraz wyślij wynik koledze',4),
        ('czy potrafisz coś obliczyć',3),
        ('przygotuj raport',3),
    ]
    data['challenge'] = [{'text': t, 'label': l} for t,l in challenges]
    data['contract'] = {'labels': LABELS, 'updates': 200, 'seed':15102026,
        'selection':'best dev accuracy, then CE; final once after selection',
        'arguments':'explicit structured expression/variable/bounds; no natural language argument extraction',
        'challenge':'Includes negation, unsupported math and mixed intents; no guarantee of OOD rejection',
        'deployment':'candidate only; no active_system mutation'}
    groups = [set(r['text'] for r in data[k]) for k in ['train','dev','combinations','new_phrasings','challenge']]
    assert all(not groups[i]&groups[j] for i in range(len(groups)) for j in range(i))
    return data

class TaskRouter(nn.Module):
    def __init__(self,hidden_width=32):
        super().__init__()
        self.hidden_width=hidden_width
        self.context = nn.GRU(96,hidden_width,batch_first=True,bidirectional=True)
        self.output = nn.Linear(2*hidden_width,5)
    def forward(self, features, lengths):
        p = nn.utils.rnn.pack_padded_sequence(features,lengths.cpu(),batch_first=True,enforce_sorted=False)
        _,h = self.context(p)
        return self.output(torch.cat([h[-2],h[-1]],-1))

class FrozenFeatures:
    def __init__(self, memory):
        self.memory=memory.eval();self.cache={}
        for p in memory.parameters():p.requires_grad_(False)
    def batch(self,texts):
        if not isinstance(texts,(list,tuple)) or not texts or any(not isinstance(t,str) or not t.strip() or len(t)>256 for t in texts):
            raise ValueError('Expected nonempty text batch; each text must contain nonwhitespace characters and have length 1..256')
        words=[re.findall(r'\w+|[^\w\s]',t.lower()) for t in texts]
        missing=sorted(set(w for ws in words for w in ws)-set(self.cache))
        if missing:
            if any(len(w)>32 or any(c not in VOCAB for c in w) for w in missing):raise ValueError('Unsupported encoder input')
            tokens=torch.zeros(len(missing),max(map(len,missing)),dtype=torch.long)
            for i,w in enumerate(missing):tokens[i,:len(w)]=torch.tensor([VOCAB[c] for c in w])
            with torch.no_grad():encoded=self.memory.names(tokens)
            self.cache.update({w:v.detach() for w,v in zip(missing,encoded)})
        lengths=torch.tensor([len(ws) for ws in words]);features=torch.zeros(len(texts),int(lengths.max()),96)
        for i,ws in enumerate(words):features[i,:len(ws)]=torch.stack([self.cache[w] for w in ws])
        return features,lengths

def evaluate(m, encoder, rows):
    if not rows:raise ValueError('Cannot evaluate an empty dataset')
    records=[];ce=0
    with torch.no_grad():
        for start in range(0,len(rows),64):
            part=rows[start:start+64];x,l=encoder.batch([r['text'] for r in part]);logits=m(x,l)
            gold=torch.tensor([r['label'] for r in part]);ce+=float(nn.functional.cross_entropy(logits,gold,reduction='sum'))
            prob=logits.softmax(-1)
            for r,p in zip(part,prob):
                pred=int(p.argmax());records.append(dict(text=r['text'],expected=LABELS[r['label']],predicted=LABELS[pred],correct=pred==r['label'],confidence=float(p.max())))
    return {'n':len(rows),'correct':sum(r['correct'] for r in records),'ce':ce/len(rows),'rows':records}

def main():
    torch.set_num_threads(1);torch.manual_seed(15102026);random.seed(15102026)
    if ART.exists():raise RuntimeError('Existing trial: inspect result, never duplicate or overwrite')
    ART.mkdir(parents=True);OUT.mkdir(parents=True,exist_ok=True)
    contract=fixtures();save_json(ART/'fixtures.json',contract);contract_sha=sha(ART/'fixtures.json')
    cfgpath=SOURCE/'active_system.json';cfg=json.loads(cfgpath.read_text());protected={str(cfgpath):sha(cfgpath)}
    for k,v in cfg.items():
        if k.endswith('_checkpoint') or k=='vector_operation_signals':
            p=SOURCE/v
            if p.is_file():protected[str(p.resolve())]=sha(p)
    save_json(ART/'protected_sources.json',protected)
    system=TSISystem();encoder=FrozenFeatures(system.reasoning.base.model);m=TaskRouter()
    opt=torch.optim.AdamW(m.parameters(),lr=.002,weight_decay=0)
    gen=torch.Generator().manual_seed(51827364)
    baseline=evaluate(m,encoder,contract['dev']);train=contract['train'];best=None;progress=[]
    # Cache frozen TRAIN embeddings only before learning. No labels are cached in features.
    encoder.batch([r['text'] for r in train])
    for step in range(1,201):
        m.train();ids=torch.randint(len(train),(48,),generator=gen).tolist();batch=[train[i] for i in ids]
        x,l=encoder.batch([r['text'] for r in batch]);y=torch.tensor([r['label'] for r in batch])
        opt.zero_grad();logits=m(x,l);loss=nn.functional.cross_entropy(logits,y)
        assert torch.isfinite(loss);loss.backward();nn.utils.clip_grad_norm_(m.parameters(),1.)
        assert all(p.grad is None or torch.isfinite(p.grad).all() for p in m.parameters());opt.step()
        assert all(torch.isfinite(p).all() for p in m.parameters())
        cp=dict(model_kind='tsi_math_task_router_v1',step=step,weights=m.state_dict(),optimizer=opt.state_dict(),
            torch_rng=torch.get_rng_state(),python_rng=random.getstate(),sampler_rng=gen.get_state(),last_batch=batch,
            fixture_sha=contract_sha,protected_sources=protected,labels=LABELS)
        tmp=ART/'checkpoint.tmp';torch.save(cp,tmp);os.replace(tmp,ART/f'step_{step:03d}.pt')
        if step%25==0:
            m.eval();dev=evaluate(m,encoder,contract['dev']);key=(dev['correct'],-dev['ce'])
            progress.append(dict(step=step,loss=float(loss.detach()),dev_correct=dev['correct'],dev_n=dev['n'],dev_ce=dev['ce']))
            if best is None or key>best[0]:best=(key,step)
            print(json.dumps(progress[-1]),flush=True)
            assert all(sha(p)==s for p,s in protected.items())
            save_json(OUT/'progress.json',{'status':'running','updates':step,'budget':200,'progress':progress})
    cp=torch.load(ART/f'step_{best[1]:03d}.pt',weights_only=True);m.load_state_dict(cp['weights']);m.eval()
    results={k:evaluate(m,encoder,contract[k]) for k in ['combinations','new_phrasings','challenge']}
    final_train=evaluate(m,encoder,train)
    assert all(sha(p)==s for p,s in protected.items())
    report={'status':'completed_candidate_not_deployed','selected_step':best[1],'new_parameters':sum(p.numel() for p in m.parameters()),
        'source_model_id':cfg['model_id'],'source_memory_sha':cfg['memory_sha'],'frozen_sources_unchanged':True,
        'baseline_untrained_dev':{k:v for k,v in baseline.items() if k!='rows'},
        'train':{k:v for k,v in final_train.items() if k!='rows'},'progress':progress,'results':results,
        'fixture_sha':contract_sha,'scope':contract['contract'],'activation_eligible':False,
        'activation_reason':'Bounded exploratory trial, challenge failures and independent validation must be reviewed; no automatic activation'}
    save_json(OUT/'report.json',report)
    save_json(OUT/'progress.json',{'status':'completed','updates':200,'selected_step':best[1]})
    print(json.dumps({k:{'correct':v['correct'],'n':v['n']} for k,v in results.items()}),flush=True)

if __name__=='__main__':
    try:main()
    except Exception as e:
        save_json(OUT/'failure.json',{'status':'failed','type':type(e).__name__,'error':str(e)})
        raise
