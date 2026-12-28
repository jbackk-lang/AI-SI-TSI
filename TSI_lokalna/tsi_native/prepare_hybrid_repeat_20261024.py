from pathlib import Path
W=Path(__file__).resolve().parent
source=(W/'train_hybrid_readout_20261024.py').read_text(encoding='utf-8')
changes=[
("/'trained-readout';R.mkdir", "/'trained-readout-v2';R.mkdir"),
("torch.manual_seed(241025)","torch.manual_seed(241026)"),
("P=W/'ternary-readout-20261024'", "P=W/'hybrid-memory-20261024/trained-readout'"),
("'Czy informacja jest potwierdzona?']:", "'Czy informacja jest potwierdzona?', 'Jaki kolor ma plecak Piotra?', 'Jaki kolor ma plecak Katarzyny?', 'Jaki kolor ma plecak Tomasza?', 'Jaki kolor ma plecak Zofii?', 'Jakiego koloru jest rower Adama?', 'Jakiego koloru jest rower Doroty?', 'Co wiadomo o książce Pawła?', 'Co wiadomo o książce Barbary?']:"),
("withheld_examples=16,", "withheld_examples=48,"),
("for name in ('Ewy','Kuby','Heleny'):", "for name in ('Ewy','Kuby','Heleny','Ireny','Leona'):"),
("frozen_rules_unchanged=True,all_T_or_absent_status_path_unchanged=True,production_changed=False,", "frozen_rules_unchanged=True,all_T_or_absent_status_path_unchanged=True,production_changed=False,\n repeated_control_before=parent['actual_exact'],repeated_control_after=sum(r['exact'] for r in actual[:9]),repeated_control_total=9,\n fresh_names_exact=sum(r['exact'] for r in actual[9:]),fresh_names_total=6,\n qualifies_without_repeated_control_regression=sum(r['exact'] for r in actual[:9])>=parent['actual_exact'],")]
for old,new in changes:
 assert source.count(old)==1,(old,source.count(old))
 source=source.replace(old,new)
target=W/'train_hybrid_readout_repeat_20261024.py'
assert not target.exists(),'Preserve existing run'
target.write_text(source,encoding='utf-8')
print(target.name)
