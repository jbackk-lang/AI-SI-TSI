import unittest
from .budget_view import describe
class BudgetViewTests(unittest.TestCase):
 def setUp(self):self.record=dict(synthetic=True,as_of='2026-10-29',plan=dict(balance_gr=600000,reserve_gr=100001,allowance_gr=1310,to_fund_gr=0,to_buffer_gr=0,to_debt_gr=0,left_gr=498689,next_payday='2026-10-31'))
 def test_pl_uses_exact_minor_units_and_marks_draft(self):
  text=describe(self.record);self.assertIn('Saldo: 6000.00 PLN',text);self.assertIn('Rezerwa: 1000.01 PLN',text);self.assertIn('Dane syntetyczne.',text);self.assertIn('Projekt do sprawdzenia.',text)
 def test_en_is_consistent(self):
  text=describe(self.record,'en');self.assertIn('Balance: 6000.00 PLN',text);self.assertIn('Draft for review.',text);self.assertNotIn('Saldo',text)
 def test_float_amounts_are_rejected(self):
  self.record['plan']['balance_gr']=1.25
  with self.assertRaises(ValueError):describe(self.record)
if __name__=='__main__':unittest.main()
