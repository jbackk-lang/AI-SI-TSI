import json
from pathlib import Path
from .runtime import load_runtime
from .test_context_commands import CASES,CONTROLS

def main():
 runtime=load_runtime();outputs=[];controls=[]
 for context,command,expected in CASES:
  out=runtime.answer(json.dumps(dict(context=context,command=command),ensure_ascii=False),task='context_command')
  outputs.append(dict(context=context,command=command,expected=expected,response=out,exact=bool(out.get('text')==expected and out.get('plan_match') and out.get('all_command_tokens_assigned'))))
 for context,command,status,reason in CONTROLS:
  out=runtime.execute_context_command(context,command)
  controls.append(dict(context=context,command=command,response=out,exact=out.get('status')==status and out.get('reason')==reason and not out.get('text')))
 report=dict(exact=sum(x['exact'] for x in outputs),total=len(outputs),controls_exact=sum(x['exact'] for x in controls),controls_total=len(controls),logic_verified=runtime.logic.verify(),command_matrix_verified=runtime.context_commands.verify(),outputs=outputs,controls=controls,weights_changed=False)
 (Path(__file__).parent/'data/grammar/commands-runtime-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps({k:v for k,v in report.items() if k not in ('outputs','controls')}))
 for row in outputs:
  if not row['exact']:print(row['command'],row['response'].get('text'),row['response'].get('reason'))
if __name__=='__main__':main()
