from pathlib import Path
import json,pytest,hashlib
import torch
from language_solver_bridge import LanguageSolverBridge,parse
from active_language_writer import load_active,ROOT
DATA=ROOT/'language_bridge_experiment'
CASES=[dict(r,set_name=name) for name in ['acceptance.json','fresh.json'] for r in json.loads((DATA/name).read_text(encoding='utf-8'))['cases']]
@pytest.fixture(scope='module')
def bridge():
 torch.set_num_threads(1);return LanguageSolverBridge()
@pytest.mark.parametrize('row',CASES,ids=lambda r:r['set_name']+str(r['id']))
def test_full_pipeline_with_active_larger_writer(bridge,row):
 r=bridge.run(row['text']);assert r['status']==row['status'],r
 if row['status']=='solved':
  exact=row['exact'] if isinstance(row['exact'],list) else [row['exact']];units=row['unit'] if isinstance(row['unit'],list) else [row['unit']]
  assert r['verified'] and r['verification']['solver_substitution']
  assert [a['meaning']['exact'] for a in r['answers']]==exact
  assert [a['meaning']['unit'] for a in r['answers']]==units
  assert all(a['meaning_preserved'] for a in r['answers'])
@pytest.mark.parametrize('style',[0,1])
def test_symbolic_and_fractional_answers_both_styles(bridge,style):
 r=bridge.run('Koło ma promień 3 cm. Oblicz pole w cm².',style)
 assert r['status']=='solved' and r['answers'][0]['meaning']['exact']=='9*pi'
@pytest.mark.parametrize('text',[
 'Kwadrat ma bok 3 cm. Dodaj do wyniku 7. Podaj pole w cm².',
 'Kwadrat nie ma boku 3 cm. Podaj pole w cm².',
 'Kwadrat ma bok 3 cm lub 8 cm. Podaj pole w cm².',
 'Kwadrat ma bok 3 kg. Podaj pole w cm².',
 'Kwadrat ma bok 3 cm. Podaj pole w cm². Nie uwzględniaj boku.',
 'Prostokąt ma długość 3 cm i szerokość 4 cm. Wysokość wynosi 5 cm. Podaj pole w cm².'])
def test_extra_meaning_is_never_dropped(bridge,text):assert bridge.run(text)['status']=='needs_clarification'
def test_names_missing_unknown(bridge):
 r=bridge.run('Prostokąt ma długość 3 cm. Podaj pole w cm².')
 assert r['status']=='needs_clarification' and 'szerokość prostokąta' in r['message']
def test_active_capacity_is_real():
 model,_=load_active();assert sum(p.numel() for p in model.parameters())==253668
 assert model.model.gru.hidden_size==192
def test_previous_checkpoint_can_be_loaded_for_rollback(tmp_path):
 config=json.loads((ROOT/'active_language_writer.json').read_text());path=tmp_path/'previous.json';path.write_text(json.dumps(config['previous']))
 model,_=load_active(path);assert sum(p.numel() for p in model.parameters())==32308
def test_modified_weight_hash_refused(tmp_path):
 config=json.loads((ROOT/'active_language_writer.json').read_text());config['sha256']='0'*64;path=tmp_path/'invalid.json';path.write_text(json.dumps(config))
 with pytest.raises(ValueError):load_active(path)
