"""Install shared dialogue version refresh and source/panel context precedence."""
import ast,shutil
from pathlib import Path
ROOT=Path(__file__).parent
CONSUMERS=[Path('C:/Users/jback/Downloads/a/TSI-MUZ'),Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app')))]

def main():
    for root in CONSUMERS:
        backup=root/'backups/before-generator-v3-20261101';backup.mkdir(parents=True,exist_ok=True)
        for name in ('application_dialogue_client.py','application_dialogue_worker.py','application_tsi_gateway.py'):
            if not (backup/name).exists():shutil.copy2(root/name,backup/name)
        shutil.copy2(ROOT/'application_source_routing_20261101.py',root/'application_source_routing.py')
        gateway=root/'application_tsi_gateway.py';text=gateway.read_text(encoding='utf-8')
        if 'self.source_routing=' not in text:
            text=text.replace(" def _run(self,request,context=None,memory_profile=\"local\"):\n", " def _run(self,request,context=None,memory_profile=\"local\"):\n  from application_source_routing import SourceRouting\n  if not hasattr(self,'source_routing'):self.source_routing=SourceRouting()\n  prefer_source=self.source_routing.prefer(request,memory_profile)\n",1)
            text=text.replace("if operation=='text':\n     from concept_reference", "if operation=='text' and not prefer_source:\n     from concept_reference",1)
            text=text.replace("payload=request.get('params',{}) if operation=='memory' else request", "payload=request.get('params',{}) if operation=='memory' else dict(request,_prefer_source_dialogue=prefer_source)",1)
            text=text.replace("result=self.dialogue.request(operation,payload,memory_profile,progress=lambda phase:self.activity.phase(memory_profile,phase))", "result=self.dialogue.request(operation,payload,memory_profile,progress=lambda phase:self.activity.phase(memory_profile,phase))\n    self.source_routing.observe(request,memory_profile,result,prefer_source)",1)
        text=text.replace("'dialogue_generator_deployed':False", "'dialogue_generator_deployed':bool(getattr(getattr(self,'dialogue',None),'runtime_status',{}).get('source_generator',{}).get('enabled')),'dialogue_runtime':getattr(getattr(self,'dialogue',None),'runtime_status',{})")
        text=text.replace('self.source_routing=SourceRouting()', 'self.source_routing=SourceRouting(self.root)')
        text=text.replace("  prefer_source=self.source_routing.prefer(request,memory_profile)\n  if not isinstance(request,dict):raise ValueError('Wymagany obiekt zadania.')", "  if not isinstance(request,dict):raise ValueError('Wymagany obiekt zadania.')\n  prefer_source=self.source_routing.prefer(request,memory_profile)")
        ast.parse(text);gateway.write_text(text,encoding='utf-8')
        worker=root/'application_dialogue_worker.py';text=worker.read_text(encoding='utf-8')
        text=text.replace("result=panel_reply(payload.get('text',''),payload.get('panel_frame'),previous,payload.get('language','pl'))", "result=None if payload.get('_prefer_source_dialogue') else panel_reply(payload.get('text',''),payload.get('panel_frame'),previous,payload.get('language','pl'))")
        text=text.replace("'response_language':payload.get('language','pl')}","'response_language':payload.get('language','pl'),'task_context':payload.get('task_context')}")
        if "result['tsi_runtime']" not in text:
            text=text.replace("        reply={'result':result}", "        from grounded_sentence_service import describe\n        result['tsi_runtime']={'revision':getattr(app,'RUNTIME_REVISION','legacy'),'source_generator':describe(app),'application_model_id':app.model_id,'source_generator_used':bool(result.get('generator_version'))}\n        reply={'result':result}")
        ast.parse(text);worker.write_text(text,encoding='utf-8')
        client=root/'application_dialogue_client.py';text=client.read_text(encoding='utf-8')
        text=text.replace('import atexit,json,os,queue,subprocess,sys,threading,time','import atexit,hashlib,json,os,queue,subprocess,sys,threading,time')
        if 'def source_signature' not in text:
            text=text.replace('    def close(self):', '''    def source_signature(self):
        configuration=json.loads((self.root/'tsi_math_service.json').read_text(encoding='utf-8'))
        source=(self.root/configuration['root']).resolve().parent
        config=json.loads((source/'config.json').read_text(encoding='utf-8'))
        paths=[source/'assistant.py',source/'grounded_sentence_service.py',source/'config.json']
        worker=config.get('grounded_sentence',{}).get('worker')
        if worker:
            base=Path(worker).parent
            paths.extend(base/name for name in ('grounded_sentence_worker_20261101.py','native_source_commands_20261101.py','field_sentence_generator_20261101.py','source_clause_relations_20261101.py','answer_feedback_20261101.py'))
        fingerprint=hashlib.sha256()
        for path in paths:
            fingerprint.update(str(path).encode());fingerprint.update(path.read_bytes() if path.is_file() else b'MISSING')
        return fingerprint.hexdigest()

    def close(self):''',1)
            text=text.replace('                process.terminate()\n                try:process.wait(timeout=3)', '                if process.stdin:process.stdin.close()\n                try:process.wait(timeout=5)')
            text=text.replace('                except subprocess.TimeoutExpired:process.kill();process.wait()', '                except subprocess.TimeoutExpired:process.terminate();process.wait(timeout=3)')
            text=text.replace('        with self.lock:\n            if self.process', '        with self.lock:\n            signature=self.source_signature()\n            if getattr(self,\'loaded_signature\',None)!=signature:self.close()\n            if self.process',1)
            text=text.replace('                process=self.process\n', '                self.loaded_signature=signature\n                process=self.process\n',1)
            text=text.replace("            return result['result']", "            self.runtime_status=result['result'].get('tsi_runtime',{})\n            return result['result']")
        if "manifest=config.get('grounded_sentence'" not in text:
            text=text.replace("        worker=config.get('grounded_sentence',{}).get('worker')", "        manifest=config.get('grounded_sentence',{}).get('manifest')\n        if manifest:paths.append((source/manifest).resolve())\n        worker=config.get('grounded_sentence',{}).get('worker')")
            text=text.replace('            base=Path(worker).parent', '            base=(source/worker).resolve().parent')
            text=text.replace('                except subprocess.TimeoutExpired:process.terminate();process.wait(timeout=3)', '                except subprocess.TimeoutExpired:\n                    process.terminate()\n                    try:process.wait(timeout=3)\n                    except subprocess.TimeoutExpired:process.kill();process.wait(timeout=3)')
        if "source/'request_contract.py'" not in text:
            text=text.replace("paths=[source/'assistant.py',source/'grounded_sentence_service.py',source/'config.json']", "paths=[source/'assistant.py',source/'grounded_sentence_service.py',source/'config.json',source/'request_contract.py',source/'tsi_shared/planner.py',source/'tsi_shared/tasks.py']")
        ast.parse(text);client.write_text(text,encoding='utf-8')
        print(root.name+': source/panel routing and shared TSI runtime refresh installed')

if __name__=='__main__':main()
