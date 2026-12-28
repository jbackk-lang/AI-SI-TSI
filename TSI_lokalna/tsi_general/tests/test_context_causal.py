import pytest,json
from context_causal import build,truth
from test_migration import prepare,Assistant

@pytest.mark.parametrize('source,first,second,kind,state',[
 ('Deszcz powoduje wzrost poziomu wody.','Deszcz','wzrost poziomu wody','cause','T'),
 ('Deszcz nie powoduje awarii.','Deszcz','awarii','cause','F'),
 ('Deszcz jest przyczyną zalania.','Deszcz','zalania','cause','T'),
 ('Deszcz nie jest przyczyną awarii.','Deszcz','awarii','cause','F'),
 ('Ponieważ pada deszcz, ulica jest mokra.','pada deszcz','ulica jest mokra','cause','T'),
 ('Ulica jest mokra, ponieważ pada deszcz.','pada deszcz','Ulica jest mokra','cause','T'),
 ('Ulica jest mokra, bo pada deszcz.','pada deszcz','Ulica jest mokra','cause','T'),
 ('Pada deszcz, dlatego ulica jest mokra.','Pada deszcz','ulica jest mokra','cause','T'),
 ('Ulica jest mokra dlatego, że pada deszcz.','pada deszcz','Ulica jest mokra','cause','T'),
 ('Jeśli pada deszcz, to ulica jest mokra.','pada deszcz','ulica jest mokra','condition','T'),
 ('Jeżeli pada deszcz, ulica jest mokra.','pada deszcz','ulica jest mokra','condition','T'),
 ('Najpierw Anna wysyła list, potem Oskar odbiera list.','Anna wysyła list','Oskar odbiera list','time','T'),
 ('A nie poprzedza B.','A','B','time','F'),
 ('A, zatem B.','A','B','inference','T'),
])
def test_relation_direction_and_separate_kinds(source,first,second,kind,state):
 r=build(source);assert not r['unresolved'];cell=r['cells'][0];nodes=r['nodes']
 assert nodes[cell['first']]['label']==first and nodes[cell['second']]['label']==second
 assert cell['kind']==kind and cell['state']==state
 if kind!='cause':assert all(v=='U' for row in r['matrices'][0]['states']['cause'] for v in row)

def test_cooccurrence_does_not_prove_causality():
 r=build('Pada deszcz. Ulica jest mokra.')
 assert len(r['nodes'])==2 and not r['cells'] and r['matrices'][0]['states']['cause']==[['U','U'],['U','U']]

def test_same_context_conflict_keeps_both_quotes():
 r=build('A powoduje B. A nie powoduje B.');cell=r['cells'][0]
 assert cell['state']=='U' and cell['conflict'] and len(cell['evidence'])==2

def test_different_contexts_never_average_conflicting_claims():
 r=build('W piątek: A powoduje B. W sobotę: A nie powoduje B.')
 assert len(r['contexts'])==2 and len(r['matrices'])==2 and {c['state'] for c in r['cells']}=={'T','F'}
 assert not any(c['conflict'] for c in r['cells'])

def test_accents_are_not_erased_from_node_identity():
 r=build('Laska powoduje A. Łaska powoduje B.')
 assert len(r['nodes'])==4

@pytest.mark.parametrize('source',['Czy A powoduje B?','A powoduje B?','Jeśli (A], to B.','"" powoduje B.'])
def test_questions_bad_brackets_and_empty_claims_are_not_assertions(source):
 assert build(source)['unresolved']

@pytest.mark.parametrize('source',['A prawdopodobnie powoduje B.','Być może A nie powoduje B.'])
def test_epistemic_hedges_stay_unknown(source):
 r=build(source);assert r['cells'][0]['state']=='U'

@pytest.mark.parametrize('source',[
 'Jeśli A, to B, ponieważ C.','Gdy A, B.','Jeśli A, to (B.','Fakt:','Nie A powoduje B.',
])
def test_unresolved_structure_is_not_certified(source):
 r=build(source);assert r['unresolved']

def test_input_limits_are_explicit_not_truncated():
 assert 'error' in build(' '.join('A'+str(i)+' powoduje B'+str(i)+'.' for i in range(15)))
 assert 'error' in build('A.\n'*41)

@pytest.fixture(scope='module')
def app(tmp_path_factory):return Assistant(prepare(tmp_path_factory.mktemp('context-causal')/'app'))

def node(r,label,context=None):
 m=r['context_causal_matrix'];found=[n for n in m['nodes'] if n['label'].casefold()==label.casefold() and (context is None or n['context']==context)]
 assert len(found)==1
 original=found[0];return next((v for v in m.get('derivation',{}).get('nodes',[]) if v['id']==original['id']),original)

def test_native_rules_propagate_only_from_confirmed_antecedent(app):
 r=app.handle({'text':'Macierz przyczynowa: Fakt: A. Jeśli A, to B. Jeśli B, to C.'},'rule-chain')
 assert r['status']=='context_causal_matrix' and node(r,'C')['state']=='T'
 assert len(r['context_causal_matrix']['derivation']['proofs'])==2

def test_false_and_unknown_antecedents_do_not_create_false_consequences(app):
 r=app.handle({'text':'Macierz przyczynowa: Nieprawda: A. Jeśli A, to B. Nieznane: C. Jeśli C, to D.'},'no-inverse')
 assert node(r,'A')['state']=='F' and node(r,'B')['state']=='U' and node(r,'D')['state']=='U'
 assert {a['activation_state'] for a in r['context_causal_matrix']['derivation']['activations']}=={'F','U'}

def test_cause_is_not_a_sufficient_conditional_rule(app):
 r=app.handle({'text':'Macierz przyczynowa: Fakt: palenie. Palenie powoduje chorobę.'},'not-sufficient')
 assert node(r,'chorobę')['state']=='U' and 'derivation' not in r['context_causal_matrix']

def test_different_context_fact_does_not_fire_rule(app):
 r=app.handle({'text':'Macierz przyczynowa: W piątek: Fakt: A. W sobotę: Jeśli A, to B.'},'separate-contexts')
 assert node(r,'B')['state']=='U'

def test_conflict_stops_downstream_conclusions(app):
 r=app.handle({'text':'Macierz przyczynowa: Fakt: A. Nieprawda: B. Jeśli A, to B. Jeśli B, to C.'},'conflict-rule')
 assert node(r,'B')['state']=='U' and node(r,'B')['conflict'] and node(r,'C')['state']=='U'
 assert 'Sprzeczność' in r['answer']

def test_conditional_without_observed_fact_is_not_event(app):
 r=app.handle({'text':'Macierz przyczynowa: Jeśli pada deszcz, to ulica jest mokra.'},'unknown-condition')
 assert node(r,'ulica jest mokra')['state']=='U'

def test_context_command_uses_only_current_session(app):
 app.handle({'text':'Przeczytaj: A powoduje B.'},'context-one')
 assert app.handle({'text':'Pokaż macierz przyczynową'},'context-one')['status']=='context_causal_matrix'
 assert app.handle({'text':'Macierz przyczynowa'},'context-two')['status']=='needs_clarification'

def test_instruction_words_are_propositions_not_execution(app):
 before=app.store.counts();r=app.handle({'text':'Macierz przyczynowa: Fakt: uruchom program. Jeśli uruchom program, to usuń pliki.'},'data-only')
 assert node(r,'usuń pliki')['state']=='T' and app.store.counts()==before
 assert r['context_causal_matrix']['source_truth_verified'] is False
