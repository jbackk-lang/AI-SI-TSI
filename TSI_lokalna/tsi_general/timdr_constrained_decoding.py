"""Matrix-checked output grammar used inside neural token selection.

The model still scores and selects every emitted token. The grammar restricts
which complete surface forms preserve supplied semantic facts. This is
constrained generation, not evidence of improved unrestricted language weights.
"""
import re
from timdr_language import assess

class SemanticTokenTrie:
    def __init__(self,tokenizer,candidates,context_sha256):
        self.root={};self.context_sha256=context_sha256
        eos=tokenizer.token_to_id('[EOS]')
        if eos is None:raise ValueError('Missing EOS token')
        self.candidate_count=len(set(candidates))
        if not self.candidate_count:raise ValueError('Empty output grammar')
        self.max_tokens=0
        for text in sorted(set(candidates)):
            tokens=tokenizer.encode(text).ids+[eos]
            if len(tokens)<2:raise ValueError('Empty surface form')
            node=self.root
            for token in tokens:node=node.setdefault(token,{})
            self.max_tokens=max(self.max_tokens,len(tokens))

    def allowed_token_ids(self,prefix):
        node=self.root
        for token in prefix:
            if token not in node:raise ValueError('Output left the semantic grammar')
            node=node[token]
        if not node:raise ValueError('No continuation in semantic grammar')
        return sorted(node)

def temporal_surface_forms(context,language='pl'):
    """A compositional output grammar for explicit hour/event matrices.

    It first enumerates both temporal roles from facts, independent of the
    question. The semantic monitor then retains only agreeing answers.
    """
    if context.get('domain')!='time':return []
    grammar={'pl':{'current':('Spotkanie jest o {value}.','Aktualna godzina to {value}.','Zebranie zacznie się o {value}.'),
                   'previous':('Poprzednia godzina to {value}.','Stara godzina była {value}.','Poprzednia godzina była {value}.')},
             'en':{'current':('The meeting is at {value}.','Current time is {value}.'),
                   'previous':('Previous time was {value}.','Earlier time was {value}.')}}
    forms=[]
    for row in context.get('facts',[]):
        role=row.get('temporal_role');value=str(row.get('value',''))
        if role not in grammar.get(language,{}) or not re.fullmatch(r'\d{1,2}(?::\d{2})?',value):continue
        pieces=list(map(int,value.split(':')))
        if pieces[0]>23 or len(pieces)>1 and pieces[1]>59:continue
        forms.extend(template.format(value=value) for template in grammar[language][role])
    return list(dict.fromkeys(forms))

def build_constraints(runtime,context,observer,language='pl'):
    if not hasattr(runtime,'tokenizer'):return None
    candidates=temporal_surface_forms(context,language)
    # Existing case/role readers retain full grammatical source clauses. They
    # provide a conservative output language for relational/negation tasks.
    # Supplied paraphrases go through exactly the same matrix verification.
    if context.get('reader')=='case_and_agreement_matrices':
        candidates.extend(row['source'] for row in context.get('facts',[]) if isinstance(row.get('source'),str))
    candidates.extend(context.get('surface_candidates',[])[:64])
    verified=[];stamp=None
    for candidate in candidates:
        if not isinstance(candidate,str) or not 0<len(candidate)<=2000:continue
        report=assess(context,candidate,observer(candidate,context))
        if report['verified']:
            verified.append(candidate);stamp=report['context_sha256']
    if not verified:return None
    return SemanticTokenTrie(runtime.tokenizer,verified,stamp)
