"""Frozen synthetic protocol, teacher labels, three seeds and no final-set selection."""
import copy,hashlib,json,random,time
from pathlib import Path
import torch
from torch import nn
from relations import MODELS,BASE,UNITS,solve_relation
from relation_student import RelationStudent,MODELS_LIST,ROLES,batch,predict,features

DEST=Path(__file__).parent/'student_run'
TARGETS={'molar_mass':'amount','concentration':'concentration','dilution':'c2','molality':'molality','purchase':'price','containers':'each','tiles':'total','rectangle':'b','rectangle_difference':'b','triangle':'area','circle':'area','box':'c','cube':'a','cylinder':'volume','motion':'speed','density':'mass','flow':'time','sum':'b','ratio':'a','discount':'after'}
ALIASES={'n':['liczba sztuk','ilość elementów'],'each':['wielkość jednej sztuki','na jeden element'],'total':['łączna wielkość','razem'],'a':['pierwsza wielkość a'],'b':['druga wielkość b'],'price':['cena za sztukę'],'fee':['dopłata'],'area':['powierzchnia'],'perimeter':['obwód figury'],'volume':['objętość'],'radius':['promień koła'],'height':['wysokość'],'distance':['przebyta droga'],'speed':['szybkość ruchu'],'time':['czas trwania'],'amount':['ilość substancji w molach'],'concentration':['molarność'],'molar_mass':['masa jednego mola'],'solvent_mass':['masa samego rozpuszczalnika'],'c1':['stężenie przed rozcieńczeniem'],'c2':['stężenie po rozcieńczeniu'],'v1':['objętość przed rozcieńczeniem'],'v2':['objętość po rozcieńczeniu']}
PREFIXES=['','podana wielkość: ','w zadaniu: ','dane dla obiektu: ','wartość parametru: ','pomiar: ']

def fingerprint(record):
    # Row order, values and equivalent unit scales are not independent examples.
    rows=sorted(features(row).numpy().tobytes() for row in record['rows'])
    return hashlib.sha256(b''.join(rows)).hexdigest()

def corpus():
    rng=random.Random(161020261);records=[];seen=set()
    for family,spec in MODELS.items():
        kind='volume' if family=='ratio' else 'mass'
        original={key:{'value':value,'unit':unit} for key,(value,unit) in spec['defaults'].items()}
        reference=solve_relation({'model':family,'target':TARGETS[family],'output_unit':BASE[spec['fields'][TARGETS[family]]['kind']] if spec['fields'][TARGETS[family]]['kind']!='quantity' else BASE[kind],'quantity_kind':kind,'givens':original})
        assert reference['status']=='solved',(family,reference)
        canonical=reference['solutions'][0]['values'];made=[]
        attempts=0
        while len(made)<90:
            attempts+=1
            if attempts>20000:raise RuntimeError('Insufficient unique features: '+family)
            target=rng.choice(list(spec['fields'])) if family not in ('circle','cylinder') else TARGETS[family]
            rows=[];roles=[]
            for role,field in spec['fields'].items():
                if family in ('circle','cylinder') and role!=target and role not in original:continue
                field_kind=kind if field['kind']=='quantity' else field['kind']
                aliases=[field['label'],field['en']]+ALIASES.get(role,[])
                label=rng.choice(PREFIXES)+rng.choice(aliases)
                unit=BASE[field_kind]
                value='' if role==target else canonical[role]
                rows.append({'label':label,'value':value,'unit':unit});roles.append(role)
            order=rng.sample(range(len(rows)),len(rows));record={'model':family,'roles':[roles[i] for i in order],'rows':[rows[i] for i in order],'quantity_kind':kind,'target':target}
            key=fingerprint(record)
            if key in seen:continue
            seen.add(key);made.append(record)
        records.extend(made)
    # Unsupported physical tasks: no supported relation is silently assigned.
    for index in range(180):
        names=rng.sample([('temperatura','K'),('napięcie elektryczne','V'),('ładunek elektryczny','C'),('moc','W'),('natężenie prądu','A'),('ciśnienie','Pa'),('siła','N'),('częstotliwość','Hz')],3)
        record={'model':'unsupported','roles':['unknown']*3,'rows':[{'label':rng.choice(PREFIXES)+name,'unit':unit,'value':'' if j==0 else str(index+1)} for j,(name,unit) in enumerate(names)]}
        key=fingerprint(record)
        if key in seen:continue
        seen.add(key);records.append(record)
    splits={'train':[],'dev':[],'final':[]}
    for family in MODELS_LIST:
        group=[r for r in records if r['model']==family];rng.shuffle(group)
        train=int(len(group)*.6);dev=int(len(group)*.2)
        for name,part in [('train',group[:train]),('dev',group[train:train+dev]),('final',group[train+dev:])]:splits[name].extend(part)
    fingerprints={key:{fingerprint(row) for row in rows} for key,rows in splits.items()}
    assert not fingerprints['train']&fingerprints['dev'] and not fingerprints['train']&fingerprints['final'] and not fingerprints['dev']&fingerprints['final']
    return splits

def labels(rows):
    families=torch.tensor([MODELS_LIST.index(r['model']) for r in rows])
    bindings=torch.tensor([[ROLES.index(role) for role in r['roles']]+[-100]*(6-len(r['roles'])) for r in rows])
    return families,bindings

def evaluate(model,rows):
    results=[];model.eval();loss=0
    with torch.no_grad():
        for start in range(0,len(rows),128):
            part=rows[start:start+128];x,mask=batch(part);y,z=labels(part);family,bindings=model(x,mask)
            loss+=float(nn.functional.cross_entropy(family,y,reduction='sum'))
            for gold,prediction in zip(part,predict(model,part)):
                family_ok=prediction['model']==gold['model'];roles_ok=prediction['roles']==gold['roles'];confidence=min([prediction['confidence']]+prediction['role_confidences'])
                results.append({'model':gold['model'],'family_ok':family_ok,'roles_ok':roles_ok,'correct':family_ok and roles_ok,'confidence':confidence,'prediction':prediction,'input':gold['rows']})
    return {'n':len(rows),'correct':sum(r['correct'] for r in results),'family_correct':sum(r['family_ok'] for r in results),'ce':loss/len(rows),'rows':results}

def main():
    torch.set_num_threads(2);DEST.mkdir(exist_ok=False)
    splits=corpus()
    protocol={'seeds':[1610,1611,1612],'steps':800,'batch':64,'selection':'Best joint DEV accuracy, then DEV cross entropy; final opened only after all three candidates frozen.','degradation_stop':'10 percentage points below peak DEV joint accuracy after step 200','feature_overlap':0,'scope':'Synthetic composition split; known label vocabulary in new combinations. Numeric answers are not neural predictions. Existing TSI model remains frozen and unchanged.','splits':splits}
    (DEST/'protocol.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2),encoding='utf-8')
    results=[];states=[]
    for seed in protocol['seeds']:
        torch.manual_seed(seed);rng=random.Random(seed);model=RelationStudent();optimizer=torch.optim.AdamW(model.parameters(),lr=.002,weight_decay=.0001)
        baseline=evaluate(model,splits['dev']);best=copy.deepcopy(model.state_dict());key=(-1,float('-inf'));peak=0;selected=0;history=[]
        # Precompute features. Labels, numbers and role targets are never included in inputs.
        all_x,all_mask=batch(splits['train']);all_y,all_z=labels(splits['train'])
        for step in range(1,801):
            indices=rng.sample(range(len(splits['train'])),64);model.train();family,roles=model(all_x[indices],all_mask[indices]);loss=nn.functional.cross_entropy(family,all_y[indices])+nn.functional.cross_entropy(roles.reshape(-1,len(ROLES)),all_z[indices].reshape(-1))
            if not torch.isfinite(loss):raise RuntimeError('Nonfinite loss')
            optimizer.zero_grad();loss.backward();nn.utils.clip_grad_norm_(model.parameters(),2);optimizer.step()
            if step%50:continue
            dev=evaluate(model,splits['dev']);accuracy=dev['correct']/dev['n'];candidate=(dev['correct'],-dev['ce'])
            history.append({'step':step,'dev_correct':dev['correct'],'n':dev['n'],'loss':float(loss.detach())});print(json.dumps({'seed':seed,**history[-1]}),flush=True)
            if candidate>key:best=copy.deepcopy(model.state_dict());key=candidate;selected=step
            if step>=200 and peak-accuracy>=.10:break
            peak=max(peak,accuracy)
        model.load_state_dict(best);dev=evaluate(model,splits['dev']);torch.save({'weights':best,'seed':seed,'step':selected,'kind':'RelationStudent/1'},DEST/f'seed-{seed}.pt')
        results.append({'seed':seed,'selected_step':selected,'steps':step,'baseline_dev':baseline['correct'],'dev_correct':dev['correct'],'dev_n':dev['n'],'dev_ce':dev['ce'],'history':history});states.append(best)
    chosen=max(range(len(results)),key=lambda index:(results[index]['dev_correct'],-results[index]['dev_ce']))
    model=RelationStudent();model.load_state_dict(states[chosen]);dev=evaluate(model,splits['dev'])
    threshold=1.0
    for candidate in [.5,.6,.7,.8,.85,.9,.95,.97,.99]:
        accepted=[r for r in dev['rows'] if r['confidence']>=candidate]
        if accepted and sum(r['correct'] for r in accepted)/len(accepted)>=.99:threshold=candidate;break
    # Reserved final is opened once; no retraining or threshold changes follow.
    for index,result in enumerate(results):
        model.load_state_dict(states[index]);final=evaluate(model,splits['final']);result['final_correct']=final['correct'];result['final_n']=final['n']
        if index==chosen:selected_final=final
    accepted=[r for r in selected_final['rows'] if r['confidence']>=threshold];precision=sum(r['correct'] for r in accepted)/max(1,len(accepted));coverage=len(accepted)/selected_final['n']
    qualified=precision>=.98 and coverage>=.5 and selected_final['correct']/selected_final['n']>=.90
    selected=results[chosen];checkpoint=DEST/'candidate.pt';torch.save({'weights':states[chosen],'seed':selected['seed'],'step':selected['selected_step'],'kind':'RelationStudent/1'},checkpoint)
    report={'protocol_sha256':hashlib.sha256((DEST/'protocol.json').read_bytes()).hexdigest(),'split_sizes':{k:len(v) for k,v in splits.items()},'results':results,'selected_seed':selected['seed'],'threshold':threshold,'final':selected_final,'accepted':len(accepted),'accepted_correct':sum(r['correct'] for r in accepted),'coverage':coverage,'precision':precision,'qualified':qualified,'checkpoint_sha256':hashlib.sha256(checkpoint.read_bytes()).hexdigest(),'scope':protocol['scope']}
    (DEST/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('final','results')},ensure_ascii=False),flush=True)

if __name__=='__main__':main()
