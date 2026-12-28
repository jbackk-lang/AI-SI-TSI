import json
from pathlib import Path
import pytest
from test_migration import prepare,Assistant

@pytest.fixture(scope='module')
def app(tmp_path_factory):return Assistant(prepare(tmp_path_factory.mktemp('vector-language')/'app'))

@pytest.mark.parametrize('text,state',[
 ('Alicja daje książkę Oskarowi. Oskar daje książkę Markowi.','T'),
 ('Alicja daje książkę Oskarowi. Oskar daje paczkę Markowi.','F'),
 ('Alicja daje książkę Oskarowi. Marek daje książkę Oskarowi.','F'),
 ('Alicja daje książkę Oskarowi. Oskar nie daje książki Markowi.','F'),
 ('Alicja daje książkę Oskarowi. Oskar może dawać książkę Markowi.','U'),
 ('Alicja daje książkę Oskarowi. Jeśli pada deszcz, Oskar daje książkę Markowi.','U'),
 ('Alicja daje książkę Oskarowi w piątek. Oskar daje książkę Markowi w sobotę.','U'),
 ('Alicja daje zieloną książkę Oskarowi. Oskar daje czerwoną książkę Markowi.','F'),
 ('Alicja daje książkę Oskarowi. Alicja nie daje książki Oskarowi. Oskar daje książkę Markowi.','U'),
 ('Alicja daje książkę Oskarowi. Ona przekazuje ją Markowi.','U'),
])
def test_real_vector_link_and_false_or_unknown_variants(app,text,state):
 result=app.handle({'text':'Połącz informacje: '+text},'vector-'+text)
 assert result['vector_state']==state
 if state=='T':
  assert 'Alicja → Oskar → Marek' in result['answer'] and len(result['evidence'])==2
  assert any(p['state']=='T' for p in result['vector_connections']['pairs'])
 else:assert not any(p['state']=='T' for p in result.get('vector_connections',{}).get('pairs',[]))

def test_three_statement_composition_matrix_does_not_claim_chronology(app):
 text='Alicja daje książkę Oskarowi. Oskar daje książkę Markowi. Marek daje książkę Piotrowi.'
 r=app.handle({'text':'Połącz informacje: '+text},'three')['vector_connections']
 assert r['adjacency'][0][1]==1 and r['adjacency'][1][2]==1 and r['two_link_paths'][0][2]>=1
 assert r['chronology_inferred'] is False and r['state_order']==['T','F','U']
 assert r['object_identity_inferred'] is False

def test_reverse_text_order_still_finds_the_right_role_connection(app):
 text='Alicja daje książkę Oskarowi. Marek daje książkę Alicji.'
 r=app.handle({'text':'Połącz informacje: '+text},'reverse-source-order')
 assert r['vector_state']=='T' and 'Marek → Alicja → Oskar' in r['answer']
 assert r['vector_connections']['chronology_inferred'] is False

def test_role_binding_keeps_object_and_people_in_separate_vectors(app):
 import torch
 text='Alicja daje książkę Oskarowi. Oskar daje książkę Markowi.'
 r=app.handle({'text':'Połącz informacje: '+text},'binding')['vector_connections']
 basis=torch.tensor(r['role_basis']);bound=torch.tensor(r['role_matrices']);values=torch.einsum('rs,nsd->nrd',basis,bound)
 assert torch.allclose(basis@basis.T,torch.eye(4),atol=1e-5)
 assert torch.allclose(values[0,3],values[1,0],atol=1e-5)
 assert torch.allclose(values[0,2],values[1,2],atol=1e-5)
 assert not torch.allclose(values[0,0],values[1,0],atol=1e-5)

def test_context_command_and_session_separation(app):
 app.handle({'text':'Przeczytaj: Alicja daje książkę Oskarowi. Oskar daje książkę Markowi.'},'context-vector')
 r=app.handle({'text':'Jak łączą się te informacje?'},'context-vector');assert r['vector_state']=='T'
 r=app.handle({'text':'Połącz informacje'},'other-vector');assert r['status']=='needs_clarification'

def test_corrupt_model_never_fabricates_a_connection(tmp_path):
 a=Assistant(prepare(tmp_path/'broken-vector'));meta=json.loads((a.root/'artifacts/vector_language/active.json').read_text());(a.root/meta['checkpoint']).write_bytes(b'broken')
 r=a.handle({'text':'Połącz informacje: Alicja daje książkę Oskarowi. Oskar daje książkę Markowi.'},'broken')
 assert r['vector_state']=='U' and r['status']=='needs_clarification' and 'vector_connections' not in r

def test_unknown_is_not_false_and_false_dominates_unknown_in_native_logic(app):
 r=app.handle({'text':'Połącz informacje: Alicja daje książkę Oskarowi. Jeśli pada deszcz, Oskar daje książkę Markowi.'},'native-three')
 pair=next(p for p in r['vector_connections']['pairs'] if p['first']==0 and p['second']==1)
 assert pair['state']=='U' and pair['context_state']=='U' and pair['vector'][2]==max(pair['vector'])
