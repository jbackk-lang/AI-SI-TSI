import json
from pathlib import Path
from grammar_matrices import GrammarMatrices,row_product
G=GrammarMatrices()
def test_negation_is_actual_matrix_product():
 positive=G.valency('dawać');negative=G.valency('dawać',True)
 assert positive['required_case_vector']==[0,0,0,1,0,0,0]
 assert row_product(positive['required_case_vector'],G.negation_matrix)==negative['required_case_vector']==[0,1,0,0,0,0,0]
def test_all_cases_preserved_except_direct_accusative_under_negation():
 for case in ['nom','gen','dat','inst','loc','voc']:
  row=[int(c==case) for c in G.report()['case_columns']];assert row_product(row,G.negation_matrix)==row
def test_preposition_case_mask():assert G.prep_cases('do')==['gen'] and G.prep_cases('w')==['acc','loc']
def test_unknown_features_do_not_pass_agreement():assert not G.agreement({}, {})['compatible']
def test_role_masks_are_used():assert G.role_allows('noun','actor') and not G.role_allows('adjective','actor')
def test_export_is_runtime_matrices():
 path=Path(__file__).resolve().parents[1]/'data/grammar_rule_matrices.json'
 assert json.loads(path.read_text(encoding='utf-8'))==G.report()
