"""Experimental learned routing; explicit mathematical arguments; no active deployment."""
from trial import SOURCE, OUT, ART, LABELS, TaskRouter, FrozenFeatures, sha, save_json
import sys, json, subprocess, torch
from pathlib import Path
from system import TSISystem
from manager_math import run_math_task, VALIDATOR

class ExperimentalManager:
    def __init__(self, deployment=None):
        torch.set_num_threads(1)
        self.protected=json.loads((ART/'protected_sources.json').read_text(encoding='utf-8'))
        assert all(sha(p)==s for p,s in self.protected.items())
        self.system=TSISystem();self.encoder=FrozenFeatures(self.system.reasoning.base.model)
        manifest=Path(__file__).parent/'active_manager.json'
        deployment=deployment if deployment is not None else (json.loads(manifest.read_text(encoding='utf-8')) if manifest.exists() else {})
        self.model_kind=deployment.get('model_kind','legacy')
        if self.model_kind=='composite_residual':
            from composite_router import CompositeRouter
            self.checkpoint=Path(deployment['checkpoint'])
            if sha(self.checkpoint)!=deployment['sha256']:raise ValueError('Manager checkpoint checksum mismatch')
            self.model=CompositeRouter(torch.load(self.checkpoint,weights_only=True,map_location='cpu'))
        elif self.model_kind=='pretrained_residual':
            from pretrained_residual_router import PretrainedResidualRouter
            self.checkpoint=Path(deployment['checkpoint'])
            if sha(self.checkpoint)!=deployment['sha256']:raise ValueError('Manager checkpoint checksum mismatch')
            self.model=PretrainedResidualRouter(torch.load(self.checkpoint,weights_only=True,map_location='cpu'))
        elif self.model_kind=='learned_ensemble':
            from learned_ensemble import LearnedEnsemble
            self.checkpoint=Path(deployment['checkpoint'])
            if sha(self.checkpoint)!=deployment['sha256']:raise ValueError('Manager checkpoint checksum mismatch')
            self.model=LearnedEnsemble(torch.load(self.checkpoint,weights_only=True,map_location='cpu'))
        elif self.model_kind=='direct_neural':
            from full_coverage import DirectRouter
            self.checkpoint=Path(deployment['checkpoint'])
            if sha(self.checkpoint)!=deployment['sha256']:raise ValueError('Manager checkpoint checksum mismatch')
            cp=torch.load(self.checkpoint,weights_only=True,map_location='cpu')
            if cp['kind']!='DirectRouter':raise ValueError('Unexpected direct manager architecture')
            self.model=DirectRouter(cp['word_index']);self.model.load_state_dict(cp['weights']);self.model.eval()
        elif self.model_kind in ('representation_scratch','calibrated_scratch'):
            from representation_study import RepresentationStudent
            self.checkpoint=Path(deployment['checkpoint'])
            if sha(self.checkpoint)!=deployment['sha256']:raise ValueError('Manager checkpoint checksum mismatch')
            cp=torch.load(self.checkpoint,weights_only=True,map_location='cpu')
            if cp['mode']!='scratch':raise ValueError('Unexpected manager representation')
            parent=TaskRouter(256)
            if self.model_kind=='calibrated_scratch':
                from calibrated_curriculum import CalibratedStudent
                self.model=CalibratedStudent(parent,self.system.reasoning.base.model,cp['temperature'])
            else:
                self.model=RepresentationStudent(parent,self.system.reasoning.base.model,'scratch')
            self.model.load_state_dict(cp['weights']);self.model.eval()
        elif self.model_kind=='legacy':
            report=json.loads((OUT/'report.json').read_text(encoding='utf-8'))
            self.checkpoint=ART/f"step_{report['selected_step']:03d}.pt"
            cp=torch.load(self.checkpoint,weights_only=True,map_location='cpu')
            self.model=TaskRouter();self.model.load_state_dict(cp['weights']);self.model.eval()
        else:raise ValueError('Unknown manager model kind')

    def run(self, request, directory):
        directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
        explicit_goal=request.get('goal')
        if explicit_goal is not None and explicit_goal not in ('solve','solve_plot','plot'):
            return dict(execution_status='outside_input_contract',reason='goal must be solve, solve_plot or plot')
        text=request.get('instruction','')
        if explicit_goal is not None:
            text=text or {'solve':'rozwiąż podane równanie','solve_plot':'rozwiąż równanie i narysuj wykres','plot':'pokaż wykres funkcji'}[explicit_goal]
        if not isinstance(text,str) or not text.strip():
            return dict(execution_status='needs_input',missing=['instruction'])
        controlled=None
        if request.get('routing_mode')=='controlled' and explicit_goal is None:
            from controlled_intent import parse_intent
            controlled=parse_intent(text)
            if controlled['intent'] in ('clarify','unsupported'):
                return dict(execution_status='needs_input' if controlled['intent']=='clarify' else 'unsupported',predicted_intent=controlled['intent'],reason=controlled['reason'],routing=controlled['parser'])
        elif request.get('routing_mode') not in (None,'learned','controlled'):
            return dict(execution_status='outside_input_contract',reason='Unknown routing_mode')
        try:
            if self.model_kind in ('direct_neural','learned_ensemble','pretrained_residual','composite_residual'):self.model.tokenize(text)
            else:x,l=self.encoder.batch([text])
        except ValueError as e:
            return dict(execution_status='outside_input_contract',reason=str(e))
        with torch.no_grad():
            if self.model_kind in ('direct_neural','learned_ensemble','pretrained_residual','composite_residual'):logits=self.model.run([text])[0]
            else:logits=self.model.run([text],self.encoder)[0] if self.model_kind in ('representation_scratch','calibrated_scratch') else self.model(x,l)
            prob=logits.softmax(-1)[0]
        intent=explicit_goal or (controlled['intent'] if controlled else LABELS[int(prob.argmax())])
        base=dict(predicted_intent=intent,confidence=None if explicit_goal or controlled else float(prob.max()),routing='explicit user goal' if explicit_goal else controlled['parser'] if controlled else self.model_kind,
            warning='experimental candidate; unsupported requests may be misrouted; arguments supplied explicitly')
        if intent=='unsupported':return dict(**base,execution_status='unsupported')
        if intent=='clarify':return dict(**base,execution_status='needs_input',missing=['specific_goal'])
        expression=request.get('expression')
        if not isinstance(expression,str) or not expression.strip():
            return dict(**base,execution_status='needs_input',missing=['expression'])
        if request.get('variable','x')!='x':
            return dict(**base,execution_status='outside_input_contract',reason='This trial accepts only variable x')
        if intent in ['solve','solve_plot']:
            task=dict(id=request.get('id','candidate-task'),task='solve_equation',expression=expression,variable='x',plot=intent=='solve_plot',x_min=request.get('x_min',-5),x_max=request.get('x_max',5))
            result=run_math_task(task,directory)
        else:
            worker="""
import sys,json
from plot import plot_to_dict
r=json.load(sys.stdin)
print(json.dumps(plot_to_dict(r['expression'],r.get('x_min',-5),r.get('x_max',5),200)))
"""
            run=subprocess.run([sys.executable,'-B','-c',worker],cwd=str(VALIDATOR),input=json.dumps(request),text=True,encoding='utf-8',capture_output=True,check=True,timeout=30)
            data=json.loads(run.stdout)
            if data['status']!='ok':raise ValueError('Validator plot failed')
            import matplotlib
            matplotlib.use('Agg')
            import matplotlib.pyplot as plt
            fig,ax=plt.subplots(figsize=(7,4));ax.plot(data['xs'],[float('nan') if y is None else y for y in data['ys']]);ax.axhline(0,color='gray',linewidth=.7);ax.set(title=expression,xlabel='x',ylabel='f(x)');ax.grid(alpha=.25);fig.tight_layout()
            path=directory/'plot.png';fig.savefig(path,dpi=140);plt.close(fig)
            result=dict(execution_status='completed',plot_path=str(path),plot_data=data,provenance=dict(project=str(VALIDATOR),interface='plot.plot_to_dict',source_sha256=sha(VALIDATOR/'plot.py')))
            save_json(directory/'plot_result.json',result)
        assert all(sha(p)==s for p,s in self.protected.items())
        return dict(**base,result=result,execution_status=result['execution_status'])

def demo():
    # Evaluation inputs fixed before reading predictions. No routing override from expected labels.
    cases=[
        dict(id='linear',instruction='proszę rozwiąż podane równanie i podaj wynik',expression='3*x-12',expected_intent='solve',expected_solutions=['4']),
        dict(id='quadratic',instruction='wyznacz rozwiązania równania',expression='x**2-9',expected_intent='solve',expected_solutions=['-3','3']),
        dict(id='solve_and_plot',instruction='rozwiąż równanie i narysuj wykres',expression='x**2-4',expected_intent='solve_plot',expected_solutions=['-2','2']),
        dict(id='plot_only',instruction='pokaż wykres funkcji',expression='x**2+1',expected_intent='plot'),
        dict(id='missing_expression',instruction='rozwiąż podane równanie',expected_intent='solve',expected_status='needs_input'),
        dict(id='unclear',instruction='pomóż mi z matematyką',expected_intent='clarify',expected_status='needs_input'),
        dict(id='outside',instruction='zarezerwuj bilet kolejowy',expected_intent='unsupported',expected_status='unsupported'),
        dict(id='new_form',instruction='szukam rozwiązań podanego równania',expression='5*x+10',expected_intent='solve',expected_solutions=['-2']),
    ]
    save_json(ART/'execution_cases.json',cases)
    manager=ExperimentalManager();rows=[]
    for case in cases:
        request={k:v for k,v in case.items() if not k.startswith('expected_')}
        result=manager.run(request,OUT/'executions'/case['id'])
        route_ok=result.get('predicted_intent')==case['expected_intent']
        status_ok=result['execution_status']==case.get('expected_status','completed')
        task_result=result.get('result',{});tool=task_result.get('tool_result',{})
        solutions=tool.get('solver',{}).get('solutions',[])
        answer_ok=('expected_solutions' not in case or (set(solutions)==set(case['expected_solutions']) and bool(tool.get('evidence')) and all(e['zero_residual'] for e in tool['evidence'])))
        plot_ok=case['expected_intent'] not in ['plot','solve_plot'] or Path(task_result.get('plot_path','missing')).is_file()
        rows.append(dict(id=case['id'],instruction=case['instruction'],expected_intent=case['expected_intent'],predicted_intent=result.get('predicted_intent'),execution_status=result['execution_status'],route_ok=route_ok,status_ok=status_ok,answer_ok=answer_ok,plot_ok=plot_ok,passed=route_ok and status_ok and answer_ok and plot_ok,result=result))
        save_json(OUT/'execution_report.json',dict(status='running',rows=rows))
    save_json(OUT/'execution_report.json',dict(status='completed',n=len(rows),passed=sum(r['passed'] for r in rows),scope='Mostly known TRAIN wordings with new expressions; one revealed language-test wording. Integration check, not independent end-to-end generalization.',frozen_sources_unchanged=all(sha(p)==s for p,s in manager.protected.items()),rows=rows))
    print(json.dumps([dict(id=r['id'],predicted=r['predicted_intent'],passed=r['passed']) for r in rows]),flush=True)

if __name__=='__main__':
    if len(sys.argv)==1:demo()
    else:
        import argparse
        p=argparse.ArgumentParser();p.add_argument('request');p.add_argument('--output-directory',required=True);a=p.parse_args()
        result=ExperimentalManager().run(json.loads(Path(a.request).read_text(encoding='utf-8-sig')),a.output_directory)
        save_json(Path(a.output_directory)/'manager_result.json',result)
        print(json.dumps(result,ensure_ascii=False))
