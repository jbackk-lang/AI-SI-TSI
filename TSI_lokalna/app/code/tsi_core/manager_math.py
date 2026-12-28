from pathlib import Path
import json,subprocess,sys,hashlib,datetime,os
ROOT=Path(__file__).parent
VALIDATOR=ROOT.parent/'math_validator'
WORKER=r"""
import sys,json
from sympy_bridge import SymPyBridge
from sympy import sympify,Symbol,simplify
from plot import plot_to_dict
req=json.load(sys.stdin);expr=req['expression'];var=req.get('variable','x');solved=SymPyBridge(expr).solve(var);evidence=[]
for solution in solved.get('solutions',[]):
 residue=simplify(sympify(expr).subs(Symbol(var),sympify(solution)));evidence.append(dict(solution=solution,substitution_residual=str(residue),zero_residual=bool(residue==0)))
result=dict(solver=solved,evidence=evidence,completeness_claim=False)
if req.get('plot'):
 if var!='x':result['plot']=dict(status='unsupported_variable',message='Current validator plot interface supports x')
 else:result['plot']=plot_to_dict(expr,req.get('x_min',-10),req.get('x_max',10),400)
print(json.dumps(result,ensure_ascii=False))
"""
def run_math_task(request,output_directory):
 if request.get('task')!='solve_equation':raise ValueError('This adapter supports explicit solve_equation tasks')
 if not isinstance(request.get('expression'),str) or not request['expression'].strip():return dict(execution_status='needs_input',missing=['expression'])
 out=Path(output_directory);out.mkdir(parents=True,exist_ok=True);task_id=request.get('id','math-task');source=VALIDATOR/'sympy_bridge.py';provenance=dict(project=str(VALIDATOR),interface='SymPyBridge.solve(expression=0,variable)',source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),plot_interface='plot.plot_to_dict',manager_routing='explicit task metadata; learned routing not implemented');journal=out/'task_journal.jsonl'
 def event(state,**extra):
  with journal.open('a',encoding='utf-8') as f:f.write(json.dumps(dict(id=task_id,time=datetime.datetime.now(datetime.timezone.utc).isoformat(),execution_status=state,**extra),ensure_ascii=False)+'\n')
 event('running',request=request,provenance=provenance)
 try:
  completed=subprocess.run([sys.executable,'-B','-c',WORKER],cwd=str(VALIDATOR),input=json.dumps(request),text=True,encoding='utf-8',capture_output=True,timeout=30,check=True);tool=json.loads(completed.stdout);status='completed' if tool['solver'].get('status')=='ok' else 'tool_reported_error';result=dict(id=task_id,execution_status=status,request=request,tool_result=tool,provenance=provenance,truth_policy='Execution completed is not proof of mathematical theorem or completeness; substitution checks are solver evidence',scope='Explicit local math solving task and optional x plot; protected TSI models unchanged')
  if request.get('plot') and tool.get('plot',{}).get('status')=='ok':
   import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
   plot=tool['plot'];fig,ax=plt.subplots(figsize=(8,4.5));ax.plot(plot['xs'],[float('nan') if y is None else y for y in plot['ys']],label=request['expression']);ax.axhline(0,color='gray',linewidth=.8);ax.axvline(0,color='gray',linewidth=.8)
   for e in tool['evidence']:
    try:root=float(e['solution']);ax.scatter([root],[0],zorder=3);ax.annotate('x = '+e['solution'],(root,0),xytext=(8,12),textcoords='offset points')
    except ValueError:pass
   ax.set(xlabel=request.get('variable','x'),ylabel='f(x)',title=request['expression']+' = 0');ax.grid(alpha=.25);ax.legend();fig.tight_layout();path=out/'math_task_plot.png';fig.savefig(path,dpi=160);plt.close(fig);result['plot_path']=str(path.resolve())
  tmp=out/'math_task_result.tmp';tmp.write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8');os.replace(tmp,out/'math_task_result.json');event(status,output=str((out/'math_task_result.json').resolve()));return result
 except Exception as err:
  event('failed',error=type(err).__name__+': '+str(err));raise
if __name__=='__main__':
 import argparse
 parser=argparse.ArgumentParser();parser.add_argument('request');parser.add_argument('--output-directory',required=True);args=parser.parse_args();result=run_math_task(json.loads(Path(args.request).read_text(encoding='utf-8-sig')),args.output_directory);print(json.dumps(dict(status=result['execution_status'],plot=result.get('plot_path'),solutions=result.get('tool_result',{}).get('solver',{}).get('solutions')),ensure_ascii=False))
