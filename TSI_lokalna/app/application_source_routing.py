"""Choose the source conversation or current domain panel without mixing them."""
import hashlib,importlib.util,json,re
from pathlib import Path

def scope(request):
    return hashlib.sha256(json.dumps({k:request.get(k) for k in ('task_context','panel_frame')},ensure_ascii=False,sort_keys=True).encode()).hexdigest()

class SourceRouting:
    def __init__(self,root=None):self.focus={};self.root=Path(root) if root is not None else None;self.contract=None;self.contract_stamp=None
    def contract_frame(self,text):
        if self.root is None:return None
        config=json.loads((self.root/'tsi_math_service.json').read_text(encoding='utf-8'))
        path=(self.root/config['root']).resolve().parent/'request_contract.py'
        if not path.is_file():return None
        stat=path.stat();stamp=(stat.st_mtime_ns,stat.st_size)
        if stamp!=self.contract_stamp:
            spec=importlib.util.spec_from_file_location('tsi_consumer_request_contract',path)
            module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
            self.contract=module;self.contract_stamp=stamp
        frame=self.contract.identify(text)
        if frame is not None:return frame
        math_path=path.with_name('shared_math_intent.py')
        if not math_path.is_file():return None
        stat=math_path.stat();math_stamp=(stat.st_mtime_ns,stat.st_size)
        if math_stamp!=getattr(self,'math_stamp',None):
            spec=importlib.util.spec_from_file_location('tsi_shared_math_consumer_intent',math_path)
            module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
            self.math_contract=module;self.math_stamp=math_stamp
        return self.math_contract.identify(text)
    def prefer(self,request,profile):
        operation=request.get('operation','text')
        if operation=='new_conversation':self.focus.pop(profile,None);return False
        if operation!='text':return False
        if request.get('tutor_intent'):self.focus.pop(profile,None);return False
        text=request.get('text','').strip()
        if self.contract_frame(text) is not None:return True
        explicit=bool(re.match(r'(?i)^(?:przeczytaj|read|powtórz|zacytuj|repeat|quote|przepisz tekst|copy text)\s*:',text) or
            re.search(r'(?is)[.!]\s+(?:co\s+robi\w*\s+\w+|dlaczego\s+\w+|czemu\s+\w+|what\s+.+?doing)\s*[^?]*\?\s*$',text))
        if explicit:return True
        previous=self.focus.get(profile)
        if not previous or previous['scope']!=scope(request):
            self.focus.pop(profile,None);return False
        if previous.get('math_kind'):
            follow=re.match(r'(?i)^(?:zmień|zmien|jednak|poprawka|change|actually|replace|wyjaśnij wynik|wyjasnij wynik|wyjaśnij obliczenie|explain (?:the )?(?:result|calculation)|sprawdź moje rozwiązanie|sprawdz moje rozwiazanie|check my solution|dlaczego|why)\b',text)
            numeric=previous['math_kind']=='numeric' and (re.match(r'(?i)^(?:pierwszy|drugi|first|second|the first|the second|pozostałe|pozostale)\b',text) or re.fullmatch(r'[\d\s.,°+-]+',text))
            if follow or numeric:return True
        expression=re.sub(r'\b(?:sin|cos|tan|sqrt|log|exp|abs|pi|e)\b','',text,flags=re.I)
        if previous.get('awaiting_expression') and re.fullmatch(r'[\d\sxyzXYZ+\-*/^²³().,π=]+',expression):return True
        return bool(re.match(r'(?i)^(?:co robi\w*\s+|dlaczego\b|czemu\b|why\b|a\s+\w+|and\s+\w+|what\s+|co z tego wynika|co potem|co wynika z tego|co następuje)',text) or previous.get('awaiting_reference') and re.fullmatch(r'\w+[.!]?',text))
    def observe(self,request,profile,response,preferred):
        if preferred:
            if len(self.focus)>=128 and profile not in self.focus:self.focus.pop(next(iter(self.focus)))
            decision=response.get('request_decision',{})
            math_kind='motion' if response.get('compound_frame') else 'numeric' if response.get('problem_frame') else None
            if math_kind is None and response.get('status') in ('equation_audit','calculated','needs_clarification'):math_kind=self.focus.get(profile,{}).get('math_kind')
            self.focus[profile]=dict(math_kind=math_kind,scope=scope(request),awaiting_reference=response.get('clarification_reason') in ('ambiguous_pronoun','invalid_reference_choice'),
                awaiting_expression=decision.get('topic')=='function_plot' and not decision.get('execution_started'))
        elif response.get('panel_context') is not None or response.get('status')=='contextual_help':self.focus.pop(profile,None)
