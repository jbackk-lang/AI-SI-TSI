"""Nearest output-weight projection onto known-correct TRAIN/DEV margins.

No new epochs, no lookup at inference, and no final labels used as constraints.
"""
from trial import *
from protected_expansion import RUN, RESULT
from data_presentation_study import evaluate_delta
from capacity_study import new_final as revealed_capacity_final
import numpy as np
from scipy.optimize import minimize

CONS=HERE/'consolidation_artifacts'
DEST=OUT/'consolidation'

def human_final():
    groups=[
      ['wyznacz rozwiązania tego równania i pomiń jego wykres','potrzebne są jedynie zera funkcji a nie jej rysunek','rozwiązanie równania wystarczy bez pokazywania krzywej','proszę znaleźć pierwiastki nie tworząc grafiki','chcę wartości x bez dodatkowego obrazka funkcji','rysunek nie jest potrzebny wyznacz tylko niewiadomą','oblicz pierwiastki funkcji ale nie dołączaj rysunku','zamiast wykresu podaj samo rozwiązanie równania'],
      ['wyznacz rozwiązania tego równania i dodaj jego wykres','potrzebne są zarówno zera funkcji jak i jej rysunek','rozwiązanie równania pokaż wraz z krzywą funkcji','proszę znaleźć pierwiastki tworząc także grafikę','chcę wartości x razem z dodatkowym obrazkiem funkcji','rysunek też jest potrzebny wyznacz niewiadomą i pokaż wykres','oblicz pierwiastki funkcji i dołącz do nich rysunek','oprócz wykresu podaj także rozwiązanie równania'],
      ['nie wyznaczaj rozwiązań tego równania tylko pokaż wykres','potrzebny jest jedynie rysunek funkcji a nie jej zera','pokaż krzywą funkcji bez rozwiązania równania','proszę stworzyć grafikę nie szukając pierwiastków','chcę dodatkowy obrazek funkcji ale bez wartości x','niewiadoma nie jest potrzebna pokaż tylko rysunek','nie obliczaj pierwiastków funkcji dołącz jedynie rysunek','zamiast rozwiązania równania podaj sam wykres funkcji'],
      ['mam dane matematyczne i potrzebuję ustalić co z nimi zrobić','nie podałem jeszcze polecenia do mojego wyrażenia','muszę określić cel zanim rozpoczniemy obliczenia','potrzebuję pomocy w doprecyzowaniu mojego celu','nie zdecydowałem czy chcę rozwiązania czy rysunku','mam jakiś problem matematyczny ale bez szczegółów','wyrażenie mam lecz nie wybrałem operacji','chciałbym pomocy ale nie opisałem zadania'],
      ['wyślij klientowi rysunek funkcji pocztą','przetłumacz treść rozwiązania na język norweski','oblicz całkę potrójną funkcji','znajdź szóstą pochodną wyrażenia','przygotuj żart o wykresie funkcji','zarezerwuj hotel w przyszłym tygodniu','uruchom urządzenia w hali produkcyjnej','wykreśl bieżące notowania akcji z internetu'],
    ]
    return [dict(text=t,label=i,pair_group=j if i<3 else -1) for i,g in enumerate(groups) for j,t in enumerate(g)]

def preregister():
    if (RESULT/'report.json').exists():raise RuntimeError('Preregister before reading final training report')
    CONS.mkdir(parents=True,exist_ok=True);DEST.mkdir(parents=True,exist_ok=True)
    contract=json.loads((RUN/'contract.json').read_text(encoding='utf-8'))
    fresh=human_final();seen={r['text'] for key in ['train','dev','final'] for r in contract[key]}
    assert not seen&{r['text'] for r in fresh}
    save_json(CONS/'protocol.json',dict(status='preregistered_before_training_final_report',selection='best overall checkpoint chosen by DEV only',
      protected='Only source-correct initial TRAIN plus initial DEV; labels from external curriculum. No final or retention labels in constraints.',
      objective='Minimum Euclidean change of expanded output columns subject to preserving known-correct margins. All recurrent weights and original output columns frozen.',
      margin='min(0.01, 0.1 * original minimum positive margin)',max_outer=20,max_dual_iterations=2000,
      tests=fresh,scope='Known-case protection by constrained neural output weights, not a guarantee on unseen inputs. No inference lookup or truth-rule solver.'))
    print('consolidation protocol saved',flush=True)

def extract(m,encoder,rows,cols):
    fs=[];bases=[]
    with torch.no_grad():
        for offset in range(0,len(rows),64):
            batch=rows[offset:offset+64];x,l=encoder.batch([r['text'] for r in batch])
            pack=nn.utils.rnn.pack_padded_sequence(x,l.cpu(),batch_first=True,enforce_sorted=False)
            _,h=m.context(pack);hidden=torch.cat([h[-2],h[-1]],-1)
            f=hidden[:,cols];logits=m.output(hidden);base=logits-f@m.output.weight[:,cols].T
            fs.append(f.double().numpy());bases.append(base.double().numpy())
    return np.concatenate(fs),np.concatenate(bases)

def main():
    torch.set_num_threads(1)
    protocol=json.loads((CONS/'protocol.json').read_text(encoding='utf-8'))
    if (DEST/'report.json').exists():raise RuntimeError('Existing consolidation; do not duplicate')
    report=json.loads((RESULT/'report.json').read_text(encoding='utf-8'))
    old=json.loads((ART/'fixtures.json').read_text(encoding='utf-8'));contract=json.loads((RUN/'contract.json').read_text(encoding='utf-8'))
    cp=torch.load(RUN/'best.pt',weights_only=True);m=TaskRouter(256);m.load_state_dict(cp['weights']);m.eval()
    source=TaskRouter();source.load_state_dict(torch.load(ART/'step_200.pt',weights_only=True)['weights']);source.eval()
    before=copy_model(m);encoder=FrozenFeatures(TSISystem().reasoning.base.model)
    known=old['train']+old['dev']
    if protocol.get('additional_protected_revealed_diagnostics'):
        # Explicitly disclosed older diagnostics become protection/TRAIN examples.
        # Fresh generated and human final labels remain excluded.
        known+=old['new_phrasings']+old['challenge']+revealed_capacity_final()
    for path in protocol.get('additional_known_row_files',[]):
        data=json.loads(Path(path).read_text(encoding='utf-8'))
        known+=data['rows']
    known=list({r['text']:r for r in known}.values())
    reference=evaluate(source,encoder,known)
    parent_reference=None
    if protocol.get('parent_reference_checkpoint'):
        parent_cp=torch.load(protocol['parent_reference_checkpoint'],weights_only=True)
        parent_reference=TaskRouter(parent_cp['hidden_width']);parent_reference.load_state_dict(parent_cp['weights']);parent_reference.eval()
        parent_results=evaluate(parent_reference,encoder,known)['rows']
    else:parent_results=reference['rows']
    guard=[r for r,p,q in zip(known,reference['rows'],parent_results) if p['correct'] or q['correct']]
    cols=list(range(32,256))+list(range(288,512));f,base=extract(m,encoder,guard,cols)
    original=source_logits(source,encoder,guard);y=np.array([r['label'] for r in guard])
    margins=np.stack([original[np.arange(len(y)),y]-original[:,j] for j in range(5)],-1)
    margins[np.arange(len(y)),y]=np.inf
    if parent_reference is not None:
        parent_scores=source_logits(parent_reference,encoder,guard)
        parent_margin=np.stack([parent_scores[np.arange(len(y)),y]-parent_scores[:,j] for j in range(5)],-1)
        parent_margin[np.arange(len(y)),y]=np.inf
        margins=np.maximum(margins.min(-1),parent_margin.min(-1))[:,None]
    eps=np.minimum(.01,.1*margins.min(-1));assert np.all(eps>0)
    w0=m.output.weight[:,cols].detach().double().numpy();w=w0.copy();active=[];active_set=set();steps=[];alpha=np.zeros(0)
    for outer in range(1,21):
        logits=base+f@w.T;violation=eps[:,None]-(logits[np.arange(len(y)),y,None]-logits)
        violation[np.arange(len(y)),y]=-np.inf
        max_violation=float(violation.max())
        if max_violation<=1e-7:break
        order=np.argsort(violation.ravel())[::-1]
        for index in order[:100]:
            i,j=divmod(int(index),5)
            if violation[i,j]<=1e-7:break
            if (i,j) not in active_set:active.append((i,j));active_set.add((i,j))
        a=np.zeros((len(active),5*f.shape[1]));b=np.zeros(len(active))
        for k,(i,j) in enumerate(active):
            a[k,y[i]*f.shape[1]:(y[i]+1)*f.shape[1]]=f[i]
            a[k,j*f.shape[1]:(j+1)*f.shape[1]]=-f[i]
            b[k]=eps[i]-(base[i,y[i]]-base[i,j])
        gram=a@a.T;d=b-a@w0.ravel();start=np.zeros(len(active));start[:len(alpha)]=alpha
        objective=lambda z:(.5*z@gram@z-d@z,gram@z-d)
        solved=minimize(objective,start,jac=True,method='L-BFGS-B',bounds=[(0,None)]*len(active),options=dict(maxiter=2000,ftol=1e-15,gtol=1e-10,maxls=40))
        alpha=solved.x;w=(w0.ravel()+a.T@alpha).reshape(w0.shape)
        steps.append(dict(outer=outer,active_constraints=len(active),previous_max_violation=max_violation,solver_success=bool(solved.success),solver_message=str(solved.message)))
        save_json(DEST/'projection_progress.json',dict(status='running',steps=steps))
        print(json.dumps(steps[-1]),flush=True)
    with torch.no_grad():m.output.weight[:,cols]=torch.tensor(w,dtype=m.output.weight.dtype)
    guard_after=evaluate(m,encoder,guard);feasible=guard_after['correct']==len(guard)
    unchanged=all(torch.equal(v,before.state_dict()[k]) for k,v in m.state_dict().items() if k!='output.weight')
    assert unchanged
    assert torch.equal(m.output.weight[:,:32],before.output.weight[:,:32]) and torch.equal(m.output.weight[:,256:288],before.output.weight[:,256:288])
    save=dict(model_kind='tsi_task_router_consolidated_v1',hidden_width=256,weights=m.state_dict(),parent_sha=sha(RUN/'best.pt'),projection_protocol_sha=sha(CONS/'protocol.json'),guard_n=len(guard),guard_correct=guard_after['correct'],projection_steps=steps)
    tmp=CONS/'candidate.tmp';torch.save(save,tmp);os.replace(tmp,CONS/'candidate.pt')
    tests={name:rows for name,rows in [('fresh_human_final',protocol['tests']),('generated_final',contract['final']),('old_retention',old['combinations']),('revealed_initial_forms',old['new_phrasings']),('revealed_initial_challenge',old['challenge'])]}
    evaluations={name:dict(before_projection=evaluate_delta(source,before,encoder,rows),after_projection=evaluate_delta(source,m,encoder,rows)) for name,rows in tests.items()}
    result=dict(status='completed_not_deployed',parent_step=cp['step'],guard_n=len(guard),guard_correct=guard_after['correct'],feasible=feasible,projection_steps=steps,output_weight_change_l2=float(np.linalg.norm(w-w0)),other_parameters_bitwise_unchanged=unchanged,evaluations=evaluations,activation_eligible=False,
      protected_scope=protocol.get('additional_protected_revealed_diagnostics',[]),
      scope='Constrained output consolidation; known TRAIN/DEV protection is explicit. Independent human phrasings decide transfer, not feasibility alone.')
    save_json(DEST/'report.json',result)
    print(json.dumps(dict(guard_n=len(guard),guard_correct=guard_after['correct'],feasible=feasible,scores={k:{stage:{q:v[q] for q in ['n','source_correct','candidate_correct','lost','gained']} for stage,v in val.items()} for k,val in evaluations.items()})),flush=True)

def copy_model(m):
    c=TaskRouter(256);c.load_state_dict(m.state_dict());c.eval();return c

def source_logits(source,encoder,rows):
    result=[]
    with torch.no_grad():
        for offset in range(0,len(rows),64):
            x,l=encoder.batch([r['text'] for r in rows[offset:offset+64]]);result.append(source(x,l).double().numpy())
    return np.concatenate(result)

if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='--preregister':preregister()
    else:main()
