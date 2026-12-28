"""Learned character word features and separate status/action readouts.

Grammar dictionaries are never used by this model or by inference.
"""
from trial import *

class SemanticRouter(nn.Module):
    def __init__(self,teacher):
        super().__init__();self.teacher=teacher.eval()
        for p in self.teacher.parameters():p.requires_grad_(False)
        self.characters=nn.Embedding(257,16,padding_idx=0)
        self.word_features=nn.Conv1d(16,32,3,padding=1)
        self.context=nn.GRU(128,128,bidirectional=True,batch_first=True)
        self.attention=nn.Linear(256,3)
        self.status=nn.Linear(256,3);self.solve=nn.Linear(256,1);self.plot=nn.Linear(256,1)
        for head in [self.status,self.solve,self.plot]:nn.init.zeros_(head.weight);nn.init.zeros_(head.bias)
    def train(self,mode=True):
        super().train(mode);self.teacher.eval();return self
    def components(self,texts,encoder):
        frozen,lengths=encoder.batch(texts)
        words=[re.findall(r'\w+|[^\w\s]',t.lower()) for t in texts]
        flat=[w for ws in words for w in ws];vocab=list(dict.fromkeys(flat));indices={w:i for i,w in enumerate(vocab)}
        byte_words=[list(w.encode('utf-8')) for w in vocab];size=max(map(len,byte_words))
        tokens=torch.zeros(len(vocab),size,dtype=torch.long)
        for i,b in enumerate(byte_words):tokens[i,:len(b)]=torch.tensor(b)+1
        embedded=self.characters(tokens).transpose(1,2)
        chars=self.word_features(embedded).tanh();mask=torch.arange(size)[None,:]<torch.tensor([len(b) for b in byte_words])[:,None]
        lexical=chars.masked_fill(~mask[:,None,:],-1e4).amax(-1)
        learned=torch.zeros(len(texts),frozen.shape[1],32)
        for i,ws in enumerate(words):learned[i,:len(ws)]=lexical[torch.tensor([indices[w] for w in ws])]
        inputs=torch.cat([frozen,learned],-1)
        packed=nn.utils.rnn.pack_padded_sequence(inputs,lengths,batch_first=True,enforce_sorted=False)
        context,_=self.context(packed);context,_=nn.utils.rnn.pad_packed_sequence(context,batch_first=True,total_length=frozen.shape[1])
        valid=torch.arange(context.shape[1])[None,:]<lengths[:,None]
        attention=self.attention(context).transpose(1,2).masked_fill(~valid[:,None,:],-1e4).softmax(-1)
        pooled=attention@context
        with torch.no_grad():old=self.teacher(frozen,lengths)
        status=torch.stack([old[:,:3].logsumexp(-1),old[:,3],old[:,4]],-1)+self.status(pooled[:,0])
        action=torch.stack([old[:,1]-old[:,2],old[:,1]-old[:,0]],-1)+torch.cat([self.solve(pooled[:,1]),self.plot(pooled[:,2])],-1)
        energies=torch.stack([action[:,0],action.sum(-1),action[:,1]],-1)
        joint=torch.cat([status[:,0:1]+energies.log_softmax(-1),status[:,1:]],-1)
        return joint,status,action,old
    def objective(self,texts,labels,encoder,replay_n=20):
        logits,status,action,old=self.components(texts,encoder)
        status_labels=torch.where(labels<3,0,labels-2)
        loss=nn.functional.cross_entropy(status,status_labels)+.5*nn.functional.cross_entropy(logits,labels)
        supported=labels<3
        if supported.any():
            y=labels[supported];target=torch.stack([y!=2,y!=0],-1).float()
            loss=loss+nn.functional.binary_cross_entropy_with_logits(action[supported],target)
        if replay_n:loss=loss+nn.functional.kl_div(logits[-replay_n:].log_softmax(-1),old[-replay_n:].softmax(-1),reduction='batchmean')
        return loss

def evaluate_semantic(model,encoder,rows):
    records=[];ce=0
    model.eval()
    with torch.no_grad():
        for offset in range(0,len(rows),64):
            part=rows[offset:offset+64];logits=model.components([r['text'] for r in part],encoder)[0]
            labels=torch.tensor([r['label'] for r in part]);ce+=float(nn.functional.cross_entropy(logits,labels,reduction='sum'))
            for row,p in zip(part,logits.softmax(-1)):
                predicted=int(p.argmax());records.append(dict(text=row['text'],expected=LABELS[row['label']],predicted=LABELS[predicted],correct=predicted==row['label'],confidence=float(p.max())))
    return dict(n=len(rows),correct=sum(r['correct'] for r in records),ce=ce/len(rows),rows=records)

def fresh_final():
    groups=[
      ['proszę o same pierwiastki bez krzywej funkcji','wyznacz tylko niewiadomą nie potrzebuję rysunku','interesuje mnie samo rozwiązanie równania bez obrazka','chcę jedynie wartości x nie chcę grafiki','zależy mi wyłącznie na zerach funkcji a nie na wykresie','potrzebuję samych rozwiązań bez graficznej części','rysowanie pomiń proszę o obliczenie pierwiastków','podaj tylko rozwiązanie a wykresu nie twórz'],
      ['proszę o pierwiastki wraz z krzywą funkcji','wyznacz niewiadomą potrzebuję również rysunku','interesuje mnie rozwiązanie równania razem z obrazkiem','chcę wartości x i chcę też grafiki','zależy mi na zerach funkcji oraz na wykresie','potrzebuję rozwiązań z dodatkową graficzną częścią','oprócz rysowania proszę o obliczenie pierwiastków','podaj rozwiązanie a do niego utwórz wykres'],
      ['proszę o samą krzywą bez pierwiastków','nie wyznaczaj niewiadomej potrzebuję tylko rysunku','interesuje mnie sam obrazek bez rozwiązania równania','chcę jedynie grafiki nie chcę wartości x','zależy mi wyłącznie na wykresie a nie na zerach funkcji','potrzebuję samej graficznej części bez rozwiązań','liczenie pierwiastków pomiń proszę o rysunek','utwórz tylko wykres a rozwiązania nie podawaj'],
      ['nie potrafię określić jakie obliczenia chcę otrzymać','mam wyrażenie i potrzebuję wybrać cel','proszę pomóc ustalić czego oczekuję od zadania','nie wiem co dokładnie chcę zlecić','mam dane lecz polecenie nie jest jeszcze gotowe','dopiero wybieram rodzaj zadania matematycznego','brakuje mi sprecyzowanego celu dla funkcji','potrzebuję pomocy ale nie podałem zadania'],
      ['wyślij obliczone rozwiązanie do znajomego','narysuj aktualne ceny ropy z internetu','oblicz całkę powierzchniową funkcji','znajdź dwunastą pochodną wyrażenia','opłać rachunek za mieszkanie','przetłumacz opis funkcji na duński','napisz opowiadanie o wykresach','steruj robotem w fabryce'],
    ]
    return [dict(text=t,label=i) for i,g in enumerate(groups) for t in g]

def main():
    torch.set_num_threads(1);torch.manual_seed(15102032);random.seed(15102032)
    directory=HERE/'semantic_artifacts';out=OUT/'semantic'
    if directory.exists():raise RuntimeError('Existing semantic study')
    directory.mkdir();out.mkdir(parents=True)
    data=json.loads((HERE/'compositional_artifacts/contract.json').read_text(encoding='utf-8'))
    old=json.loads((ART/'fixtures.json').read_text(encoding='utf-8'))
    parent_path=HERE/'compositional_consolidation_artifacts/candidate.pt'
    parent=torch.load(parent_path,weights_only=True);teacher=TaskRouter(256);teacher.load_state_dict(parent['weights']);teacher.eval()
    model=SemanticRouter(teacher);encoder=FrozenFeatures(TSISystem().reasoning.base.model)
    previous_human=json.loads((HERE/'consolidation_artifacts/protocol.json').read_text(encoding='utf-8'))['tests']+json.loads((HERE/'compositional_consolidation_artifacts/protocol.json').read_text(encoding='utf-8'))['tests']
    final=fresh_final();all_seen={r['text'] for key in ['train','dev','final'] for r in data[key]}|{r['text'] for r in previous_human}
    assert not all_seen&{r['text'] for r in final}
    # Reuse exact last batches of the previous 600 updates, not a newly favourable sampler.
    batches=[]
    for step in range(1,601):
        state=torch.load(HERE/'compositional_artifacts'/f'step_{step:04d}.pt',weights_only=True)
        batches.append(state['last_batch'])
    contract=dict(budget=600,parent_sha=sha(parent_path),batches=batches,train=data['train'],development_human=previous_human,fresh_final=final,
      trainable_parameters=sum(p.numel() for p in model.parameters() if p.requires_grad),total_parameters=sum(p.numel() for p in model.parameters()),
      objective='Learned byte-CNN word features + word GRU + separate status/action heads; initial teacher function preserved, teacher fully frozen; external TRAIN labels only',
      selection='Old DEV zero loss; maximise previously revealed human DEV, tie generated DEV and CE; final40 excluded. Save best unrestricted diagnostic separately.',
      stop='10pp decline old DEV or human DEV from initial or prior peak; 600 updates maximum',
      independence='Earlier human finals are now DEV and not independent. New human final reserved before training. No dictionaries or reference labels at inference.')
    save_json(directory/'contract.json',contract)
    parameters=[p for p in model.parameters() if p.requires_grad];opt=torch.optim.AdamW(parameters,lr=.001,weight_decay=0)
    protected=json.loads((ART/'protected_sources.json').read_text())
    teacher_state={k:v.clone() for k,v in model.teacher.state_dict().items()}
    base_old=evaluate_semantic(model,encoder,old['dev']);base_human=evaluate_semantic(model,encoder,previous_human);base_dev=evaluate_semantic(model,encoder,data['dev'])
    # Algebraic factorisation must not change the teacher at zero residual.
    x,l=encoder.batch([r['text'] for r in previous_human])
    with torch.no_grad():transfer=float((model.components([r['text'] for r in previous_human],encoder)[0]-teacher(x,l)).abs().max())
    assert transfer<1e-4
    best_key=(base_human['correct'],-base_human['ce']);best_step=0;safe_step=0;safe_key=best_key
    initial=dict(weights=model.state_dict(),step=0);torch.save(initial,directory/'best.pt');torch.save(initial,directory/'safe.pt')
    history=[];peaks=dict(old=base_old['correct']/base_old['n'],human=base_human['correct']/base_human['n']);baseline=dict(peaks);reason='budget_completed'
    for step,batch in enumerate(batches,1):
        model.train();labels=torch.tensor([r['label'] for r in batch]);opt.zero_grad();loss=model.objective([r['text'] for r in batch],labels,encoder)
        assert torch.isfinite(loss);loss.backward();nn.utils.clip_grad_norm_(parameters,1.);assert all(p.grad is None or torch.isfinite(p.grad).all() for p in parameters);opt.step()
        assert all(torch.isfinite(p).all() for p in parameters)
        cp=dict(model_kind='tsi_semantic_router_v1',weights=model.state_dict(),optimizer=opt.state_dict(),step=step,last_batch=batch,next_batch_index=step,torch_rng=torch.get_rng_state(),python_rng=random.getstate(),parent_sha=sha(parent_path),contract_sha=sha(directory/'contract.json'),protected_sources=protected,control=dict(history=history,peaks=peaks,best_step=best_step,safe_step=safe_step))
        tmp=directory/'step.tmp';torch.save(cp,tmp);os.replace(tmp,directory/f'step_{step:04d}.pt')
        if step%50:continue
        a=evaluate_semantic(model,encoder,old['dev']);h=evaluate_semantic(model,encoder,previous_human);d=evaluate_semantic(model,encoder,data['dev'])
        lost=sum(x['correct'] and not y['correct'] for x,y in zip(base_old['rows'],a['rows']));key=(h['correct'],-h['ce'])
        current=dict(old=a['correct']/a['n'],human=h['correct']/h['n']);dropping=[k for k in current if max(baseline[k],peaks[k])-current[k]>=.10-1e-9]
        if not dropping:
            if key>best_key:best_key=key;best_step=step;torch.save(cp,directory/'best.pt')
            if lost==0 and key>safe_key:safe_key=key;safe_step=step;torch.save(cp,directory/'safe.pt')
        history.append(dict(step=step,old_correct=a['correct'],old_n=a['n'],old_lost=lost,human_dev_correct=h['correct'],human_dev_n=h['n'],generated_dev_correct=d['correct'],generated_dev_n=d['n'],best_step=best_step,safe_step=safe_step))
        print(json.dumps(history[-1]),flush=True);save_json(out/'progress.json',dict(status='running',history=history))
        assert all(torch.equal(v,teacher_state[k]) for k,v in model.teacher.state_dict().items());assert all(sha(p)==s for p,s in protected.items())
        if dropping:reason='monitor_drop_10pp:'+','.join(dropping);break
        peaks={k:max(peaks[k],current[k]) for k in peaks}
    evaluations={}
    for name in ['safe','best']:
        cp=torch.load(directory/f'{name}.pt',weights_only=True);model.load_state_dict(cp['weights']);model.eval()
        evaluations[name]={}
        for label,rows in [('fresh_human_final',final),('old_retention',old['combinations']),('previous_generated_diagnostic',data['final'])]:
            after=evaluate_semantic(model,encoder,rows);before=evaluate(teacher,encoder,rows)
            evaluations[name][label]=dict(n=len(rows),teacher_correct=before['correct'],candidate_correct=after['correct'],lost=sum(x['correct'] and not y['correct'] for x,y in zip(before['rows'],after['rows'])),gained=sum(not x['correct'] and y['correct'] for x,y in zip(before['rows'],after['rows'])),rows=[dict(**y,teacher_correct=x['correct'],teacher_predicted=x['predicted']) for x,y in zip(before['rows'],after['rows'])])
    result=dict(status='completed_candidate_not_deployed',updates=step,stop_reason=reason,best_step=best_step,safe_step=safe_step,initial_transfer_max_abs=transfer,history=history,evaluations=evaluations,trainable_parameters=contract['trainable_parameters'],total_parameters=contract['total_parameters'],teacher_weights_unchanged=True,protected_sources_unchanged=True,activation_eligible=False)
    save_json(out/'report.json',result);save_json(out/'progress.json',dict(status='completed',updates=step))
    print(json.dumps(dict(updates=step,stop=reason,best_step=best_step,safe_step=safe_step,scores={s:{k:{q:v[q] for q in ['n','teacher_correct','candidate_correct','lost','gained']} for k,v in tests.items()} for s,tests in evaluations.items()})),flush=True)

if __name__=='__main__':
    try:main()
    except Exception as e:
        save_json(OUT/'semantic/failure.json',dict(status='failed',error=type(e).__name__+': '+str(e)));raise
