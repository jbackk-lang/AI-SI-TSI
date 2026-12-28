import json,unittest
from datetime import date,datetime,timezone
from decimal import Decimal
from .task_worker import wire_json
class TaskWireTests(unittest.TestCase):
 def test_budget_dates_survive_the_solver_boundary(self):
  row={'as_of':date(2026,10,29),'due':[(date(2026,11,1),'rent',120000)]};out=json.loads(json.dumps(row,default=wire_json));self.assertEqual(out['as_of'],'2026-10-29');self.assertEqual(out['due'][0],['2026-11-01','rent',120000])
 def test_decimal_does_not_become_a_float(self):self.assertEqual(json.loads(json.dumps({'value':Decimal('0.123456789123456789')},default=wire_json))['value'],'0.123456789123456789')
 def test_timestamp_preserves_timezone(self):self.assertEqual(wire_json(datetime(2026,10,29,tzinfo=timezone.utc)),'2026-10-29T00:00:00+00:00')
 def test_unknown_objects_are_not_stringified(self):
  with self.assertRaises(TypeError):json.dumps(object(),default=wire_json)
if __name__=='__main__':unittest.main()
