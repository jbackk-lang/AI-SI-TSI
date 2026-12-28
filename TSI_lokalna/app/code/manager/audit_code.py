"""Read-only audit of saved training artifacts and edge contracts."""
from trial import *
from replay_long_loop import compare
import collections, unicodedata, copy, ast

AUDIT=OUT/'code_audit'

def normalized(t):return ' '.join(unicodedata.normalize('NFC',t.lower()).split())

def dataset_report(rows):
    grouped=collections.defaultdict(list)
    for r in rows:grouped[normalized(r['text'])].append(r)
    conflicts=[dict(text=k,labels=sorted(set(r['label'] for r in v)),n=len(v)) for k,v in grouped.items() if len(set(r['label'] for r in v))>1]
    return dict(n=len(rows),unique_normalized=len(grouped),duplicate_rows=len(rows)-len(grouped),conflicts=conflicts)

def main():
    torch.set_num_threads(1);AUDIT.mkdir(parents=True,exist_ok=True)
    datasets={};overlaps=[]
    for label,path,trainkeys,testkeys in [
       ('initial',ART/'fixtures.json',['train'],['dev','combinations','new_phrasings','challenge']),
       ('adaptive',HERE/'self_improve_artifacts/fixtures.json',['new_train'],['fresh_final']),
       ('long',HERE/'long_loop_artifacts/contract.json',['train'],['monitor_old','monitor_new','fresh_final']),
    ]:
        data=json.loads(path.read_text(encoding='utf-8'));train=[]
        for k in trainkeys:train+=data[k]
        datasets[label+'/TRAIN']=dataset_report(train)
        for k in testkeys:
            datasets[label+'/'+k]=dataset_report(data[k])
            n=len({normalized(r['text']) for r in train}&{normalized(r['text']) for r in data[k]})
            overlaps.append(dict(source=label,test=k,normalized_train_overlap=n))
    presentation=json.loads((HERE/'data_presentation_artifacts/contract.json').read_text(encoding='utf-8'))
    datasets['presentation/new_dev']=dataset_report(presentation['new_dev'])
    datasets['presentation/fresh_final']=dataset_report(presentation['fresh_final'])
    train=[r for g in presentation['train_groups'] for r in g]
    for k in ['new_dev','fresh_final']:
        overlaps.append(dict(source='presentation',test=k,normalized_train_overlap=len({normalized(r['text']) for r in train}&{normalized(r['text']) for r in presentation[k]})))
    count=lambda batches:collections.Counter((r['text'],r['label']) for b in batches for r in b)
    schedule_equal=count(presentation['paired_batches'])==count(presentation['shuffled_batches'])
    # Independently recompute all stored accuracy and transition totals.
    metric_issues=[];metrics_checked=0
    def walk(obj,path):
        nonlocal metrics_checked
        if isinstance(obj,dict):
            rows=obj.get('rows')
            if isinstance(rows,list) and rows and all('correct' in r and 'predicted' in r and 'expected' in r for r in rows):
                metrics_checked+=1
                for i,r in enumerate(rows):
                    if r['correct']!=(r['predicted']==r['expected']):metric_issues.append(path+f'.rows[{i}].correct')
                if obj.get('n')!=len(rows):metric_issues.append(path+'.n')
                if 'correct' in obj and obj['correct']!=sum(r['correct'] for r in rows):metric_issues.append(path+'.correct')
                if 'candidate_correct' in obj and obj['candidate_correct']!=sum(r['correct'] for r in rows):metric_issues.append(path+'.candidate_correct')
                if all('source_correct' in r for r in rows):
                    lost=sum(r['source_correct'] and not r['correct'] for r in rows);gained=sum(not r['source_correct'] and r['correct'] for r in rows)
                    for key,value in [('source_correct',sum(r['source_correct'] for r in rows)),('lost',lost),('gained',gained)]:
                        if key in obj and obj[key]!=value:metric_issues.append(path+'.'+key)
            for k,v in obj.items():
                if k!='rows':walk(v,path+'.'+k)
        elif isinstance(obj,list):
            for i,v in enumerate(obj):walk(v,path+f'[{i}]')
    for rel in ['report.json','self_improvement/report.json','long_loop/report.json','long_loop_replay/report.json','data_presentation/report.json']:
        walk(json.loads((OUT/rel).read_text(encoding='utf-8')),rel)
    # Check rollback of BOTH model and AdamW state against the accepted round 2.
    cp2=torch.load(HERE/'self_improve_artifacts/round_2_accepted_state.pt',weights_only=True)
    cp3=torch.load(HERE/'self_improve_artifacts/round_3_accepted_state.pt',weights_only=True)
    cp4=torch.load(HERE/'self_improve_artifacts/round_4_accepted_state.pt',weights_only=True)
    rollback={str(i):dict(weights_equal=not compare(cp2['weights'],cp['weights']),optimizer_equal=not compare(cp2['optimizer'],cp['optimizer'])) for i,cp in [(3,cp3),(4,cp4)]}
    # Mutation control: averaging batch losses must match a single balanced loss.
    m=TaskRouter();m.load_state_dict(torch.load(ART/'step_200.pt',weights_only=True)['weights']);m.eval()
    encoder=FrozenFeatures(TSISystem().reasoning.base.model)
    old=json.loads((ART/'fixtures.json').read_text(encoding='utf-8'))
    rows=old['train'][:8];x,l=encoder.batch([r['text'] for r in rows]);y=torch.tensor([r['label'] for r in rows])
    p=list(m.parameters());loss=nn.functional.cross_entropy(m(x,l),y);g=torch.autograd.grad(loss,p)
    a=nn.functional.cross_entropy(m(x[:4],l[:4]),y[:4]);ga=torch.autograd.grad(a,p)
    b=nn.functional.cross_entropy(m(x[4:],l[4:]),y[4:]);gb=torch.autograd.grad(b,p)
    gradient_error=max(float((u-(v+w)/2).abs().max()) for u,v,w in zip(g,ga,gb))
    # Same instruction should not depend materially on unrelated batch companions.
    single=evaluate(m,encoder,rows[:1])['rows'][0]
    together=evaluate(m,encoder,rows)['rows'][0]
    empty_issue=None
    try:encoder.batch(['   '])
    except Exception as e:empty_issue=type(e).__name__+': '+str(e)
    invalid_issue=None
    try:encoder.batch([None])
    except Exception as e:invalid_issue=type(e).__name__+': '+str(e)
    # Recover curriculum state needed to resume an arbitrary long-loop checkpoint.
    cp=torch.load(HERE/'long_loop_artifacts/step_0051.pt',weights_only=True)
    curriculum_keys=['hard_indices','hard_weights','regressed_indices','error_counts','relapses','prediction_histories']
    missing=[k for k in curriculum_keys if k not in cp]
    protected=json.loads((ART/'protected_sources.json').read_text())
    result=dict(status='completed',datasets=datasets,train_test_overlaps=overlaps,same_presentation_multiset=schedule_equal,
      report_metric_groups_checked=metrics_checked,metric_issues=metric_issues,rollback=rollback,
      split_gradient_max_abs_error=gradient_error,batch_companion_prediction_unchanged=single['predicted']==together['predicted'],
      invalid_input_errors=dict(whitespace=empty_issue,non_string=invalid_issue),
      arbitrary_checkpoint_missing_curriculum_keys=missing,
      frozen_sources_unchanged=all(sha(p)==s for p,s in protected.items()),
      audit_scope='Local manager training/control code and saved data. Not a formal proof of all original TSI and external-validator code.')
    save_json(AUDIT/'audit.json',result)
    print(json.dumps({k:v for k,v in result.items() if k not in ['datasets','train_test_overlaps']},ensure_ascii=False),flush=True)
    print(json.dumps({'datasets':datasets,'overlaps':overlaps},ensure_ascii=False),flush=True)

if __name__=='__main__':main()
