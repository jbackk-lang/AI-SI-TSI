from pathlib import Path
import ast,hashlib,json,shutil
W=Path(__file__).resolve().parent;APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));R=W/'truth-deployment-20261025';R.mkdir(exist_ok=True)
bundle=R/'artifacts/truth_readout';code=bundle/'code';code.mkdir(parents=True,exist_ok=True)
pending=['ternary_readout_decoder','hybrid_memory','adaptive_conversation_context'];seen={};roots=[W,APP]
while pending:
 name=pending.pop()
 if name in seen:continue
 file=next((root/(name+'.py') for root in roots if (root/(name+'.py')).is_file()),None)
 if file is None:continue
 raw=file.read_text(encoding='utf-8-sig');tree=ast.parse(raw)
 # Bundled code resolves within the package, never through a research checkout.
 lines=raw.splitlines(keepends=True);remove=set()
 for node in ast.walk(tree):
  if isinstance(node,ast.Expr) and isinstance(node.value,ast.Call):
   func=node.value.func
   if isinstance(func,ast.Attribute) and isinstance(func.value,ast.Attribute) and isinstance(func.value.value,ast.Name) and func.value.value.id=='sys' and func.value.attr=='path' and func.attr in ('append','insert'):
    remove.update(range(node.lineno-1,node.end_lineno))
  if isinstance(node,ast.ImportFrom) and node.module:pending.append(node.module.split('.')[0])
  elif isinstance(node,ast.Import):pending.extend(alias.name.split('.')[0] for alias in node.names)
 raw=''.join(line for i,line in enumerate(lines) if i not in remove);ast.parse(raw)
 (code/(name+'.py')).write_text(raw,encoding='utf-8');seen[name]=str(file)
checkpoint=W/'source-readout-rehearsal-20261025/candidate.pt';record=json.loads((checkpoint.parent/'result.json').read_text())
for file in (APP/'tsi_shared').rglob('*'):
 if file.is_file() and file.suffix in ('.py','.json') and 'artifacts' not in file.relative_to(APP/'tsi_shared').parts:
  target=code/'tsi_shared'/file.relative_to(APP/'tsi_shared');target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(file,target)
assert record['qualifies_without_repeated_control_regression'] and record['legacy_source_exact']==4 and record['withheld_control_exact']==15
assert hashlib.sha256(checkpoint.read_bytes()).hexdigest()==record['sha256']
shutil.copy2(checkpoint,bundle/'candidate.pt');shutil.copy2(W/'truth_readout_worker.py',bundle/'worker.py')
(bundle/'model.json').write_text(json.dumps(dict(enabled=True,checkpoint='candidate.pt',sha256=record['sha256'],scope='focused_memory_F_U',outputs={'F':'Ta informacja została odrzucona.','U':'Potrzebuję potwierdzenia tej informacji.'}),ensure_ascii=False,indent=2),encoding='utf-8')
shutil.copy2(W/'truth_readout_service.py',R/'truth_readout_service.py')
text=(APP/'assistant.py').read_text(encoding='utf-8');anchor=' def handle(self,data,session=\'local\',memory_profile=None):'
assert text.count(anchor)==1
text=text.replace(anchor," def truth_readout(self):\n  if not hasattr(self,'_truth_readout'):\n   from truth_readout_service import TruthReadoutService\n   self._truth_readout=TruthReadoutService(self)\n  return self._truth_readout\n"+anchor)
anchor='  result=self.incubator().apply(text.strip(),data,session,memory_profile or session,result)';assert text.count(anchor)==1
text=text.replace(anchor,anchor+'\n  result=self.truth_readout().apply(text.strip(),data,session,memory_profile or session,result)')
anchor=" def status(self):return dict(";assert text.count(anchor)==1;text=text.replace(anchor," def status(self):return dict(truth_readout=self.truth_readout().describe(),",1)
ast.parse(text);(R/'assistant.py').write_text(text,encoding='utf-8')
text=(APP/'response_language.py').read_text(encoding='utf-8');text=text.replace('PAIRS={',"PAIRS={\n'Ta informacja została odrzucona.':'This information has been rejected.',\n'Potrzebuję potwierdzenia tej informacji.':'I need confirmation of this information.',",1);ast.parse(text);(R/'response_language.py').write_text(text,encoding='utf-8')
(R/'package.json').write_text(json.dumps(dict(modules=len(seen),files=sorted(seen),model_sha256=record['sha256'],production_changed=False),indent=2),encoding='utf-8')
print(json.dumps(dict(staged_modules=len(seen),checkpoint_MB=round((bundle/'candidate.pt').stat().st_size/1e6,3))))
