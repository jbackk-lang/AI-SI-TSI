from pathlib import Path
w=Path('work/tsi-native-source');p=w/'wave_search.py';s=p.read_text(encoding='utf-8')
s=s.replace("OUT=W/'wave-search-v1'", "OUT=W/'wave-search-v2'")
s=s.replace("validation=json.loads", """# Counterbalance source identifiers: the original dev definitions all use S1.
def swapped(value):return value.replace('[S1]','[SWAP]').replace('[S2]','[S1]').replace('[SWAP]','[S2]')
for row in list(screen):
    if row['kind']=='source_definition':
        extra={**row,'prompt':swapped(row['prompt']),'answer':swapped(row['answer']),'expected_source':'S2' if row['expected_source']=='S1' else 'S1','source_label_counterfactual':True}
        screen.append(extra)
validation=json.loads""")
s=s.replace("values=[];correct=0", "values=[];correct=0;by_kind={}")
s=s.replace("values.append(float(F.nll_loss(lp.flatten(0,1),y.flatten(),ignore_index=-100)));correct+=int(selection.argmax(-1)==label[0])", "value=float(F.nll_loss(lp.flatten(0,1),y.flatten(),ignore_index=-100));hit=int(selection.argmax(-1)==label[0]);values.append(value);correct+=hit\n        group=by_kind.setdefault(row['kind'],{'nll_sum':0.,'source_correct':0,'n':0});group['nll_sum']+=value;group['source_correct']+=hit;group['n']+=1")
s=s.replace("return {'nll':sum(values)/len(values),'source_correct':correct,'n':len(rows)}", "return {'nll':sum(values)/len(values),'source_correct':correct,'n':len(rows),'by_kind':by_kind}")
s=s.replace("eligible=[r for r in trials if r['source_correct']>=baseline['source_correct']]", "eligible=[r for r in trials if all(r['by_kind'][k]['source_correct']>=v['source_correct'] for k,v in baseline['by_kind'].items())]")
s=s.replace("without fewer correct source choices", "without fewer correct source choices in any task kind; definition labels counterbalanced")
(w/'wave_search_balanced.py').write_text(s,encoding='utf-8')
(w/'wave-search-v1/PILOT_STOPPED.json').write_text('{"status":"stopped_before_conclusion","reason":"Development definition labels were all S1; counterbalance S1/S2 before selecting wave."}',encoding='utf-8')
