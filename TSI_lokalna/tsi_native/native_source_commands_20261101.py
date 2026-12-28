"""Source-bound operations using the deployed TSI neural plan executor.

The action reader only quotes a complete, unambiguous simple source clause.
It does not guess verb government, change inflections or generate new facts.
"""
import hashlib,re
from tsi_rebuild_20261028.output_constructor import OutputConstructor
from tsi_rebuild_20261028.plan_decoder import prepare
from tsi_rebuild_20261028.inflections import InflectionLexicon

_LEXICON=None
def lexicon():
    global _LEXICON
    if _LEXICON is None:_LEXICON=InflectionLexicon()
    return _LEXICON

def emit(model,text,language='pl'):
    constructor=OutputConstructor()
    source,matrix=constructor.compile({'source':text},[{'field':'source'}])
    try:item=prepare(source,matrix,max_context=model.config['max_context'])
    except ValueError:return dict(status='needs_windowing',answer='',output_verified=False,truncated=False)
    out=model.generate_plan([item],hint_strength=0.)[0]
    valid=out['plan_complete'] and out['utf8_valid'] and out['text']==text
    return dict(status='source_repetition' if valid else 'generation_error',answer=out['text'] if valid else '',
        output_verified=bool(valid),answer_language=language,
        generation_method='native_neural_plan_execution',reference_substituted=False,
        execution_record=dict(schema='tsi.source-readout/1',source_sha256=hashlib.sha256(text.encode()).hexdigest(),
                              output_sha256=hashlib.sha256(out['text'].encode()).hexdigest(),exact_source_copy=bool(valid)))

def action_question(question):
    q=question.strip().rstrip('?.!')
    match=re.fullmatch(r'(?i)co\s+(\w+)\s+(\w+)',q)
    number=None
    if match:
        requested=[r for r in lexicon().analyse(match[1]) if r['features'].get('pos')=='fin' and r['features'].get('tense')=='present']
        if not requested:return None
        actor=match[2];number={r['features'].get('number') for r in requested}
    else:
        match=re.fullmatch(r'(?i)what\s+(is|are)\s+(\w+)\s+doing',q)
        if match:actor=match[2];number={'sg' if match[1].lower()=='is' else 'pl'}
        else:
            match=re.fullmatch(r'(?i)what\s+does\s+(\w+)\s+do',q)
            if not match:return None
            actor=match[1];number={'sg'}
    return dict(actor=actor,number=number,predicate_lemmas=({r['lemma'] for r in requested} if match and 'requested' in locals() and not any(r['lemma']=='robić' for r in requested) else set()))

def action_clause(context,question):
    requested=action_question(question)
    if requested is None:return None
    actor=requested['actor'];number=requested['number']
    from english_source_roles_20261102 import reading as english_reading
    english=english_reading(context,actor)
    if english is not None:return english
    text=context.strip()
    tokens=re.findall(r'\w+|[^\w\s]',text)
    if tokens and tokens[-1]=='.':tokens.pop()
    if not 2<=len(tokens)<=16 or any(not (t.isalpha() or t.isdecimal()) for t in tokens):return None
    actor_positions=[i for i,token in enumerate(tokens) if token.casefold()==actor.casefold()]
    if len(actor_positions)!=1 or any(t.casefold()=='się' for t in tokens):return None
    actor_position=actor_positions[0]
    analyses=[lexicon().analyse(t) for t in tokens]
    subjects=[r for r in analyses[actor_position] if r['features'].get('pos')=='subst' and r['features'].get('case')=='nom']
    # Same-form accusatives make unrestricted word order ambiguous.
    candidates=subjects
    subjects=[r for r in candidates if not any(a['lexeme']==r['lexeme'] and a['features'].get('case')=='acc'
        and a['features'].get('number')==r['features'].get('number') for a in analyses[actor_position])]
    # A syncretic noun can still be the only possible explicit subject:
    # "pada deszcz", "wiatr wieje". With two possible nouns keep abstaining.
    nominative_positions={i for i,rows in enumerate(analyses) if any(r['features'].get('pos')=='subst' and r['features'].get('case')=='nom' for r in rows)}
    lexical_verbs={r['lemma'] for rows in analyses for r in rows if r['features'].get('pos')=='fin'}
    if not subjects and nominative_positions=={actor_position} and lexical_verbs and lexical_verbs <= {'padać','wiać'}:subjects=candidates
    verbs=[(i,r) for i,rows in enumerate(analyses) for r in rows if r['features'].get('pos') in ('fin','praet')]
    if len({i for i,r in verbs})!=1 or any(i==actor_position for i,r in verbs):return None
    compatible=[r for i,r in verbs if r['features'].get('pos')=='fin'
        and r['features'].get('tense')=='present' and r['features'].get('number') in number
        and any(s['features'].get('number')==r['features'].get('number') for s in subjects)]
    if requested.get('predicate_lemmas'):
        compatible=[r for r in compatible if r['lemma'] in requested['predicate_lemmas']]
    if not compatible:return None
    negations=[i for i,t in enumerate(tokens) if t.casefold()=='nie']
    if negations and negations!=[verbs[0][0]-1]:return None
    if any(t.casefold() in ('może','chyba','jeśli','jeżeli','gdyby','tylko','nigdy','zawsze') for t in tokens):return None
    for i,rows in enumerate(analyses):
        if i==actor_position:continue
        nouns=[r for r in rows if r['features'].get('pos')=='subst']
        if any(r['features'].get('case')=='nom' for r in nouns) and not any(
            r['features'].get('case') in ('acc','gen','dat','inst','loc') for r in nouns):
            return None
    return dict(text=text,actor=actor,actor_position=actor_position,negated=bool(negations),actor_features=[r['features'] for r in subjects],predicate_positions=sorted({i for i,r in verbs}),predicate_lemmas=sorted({r['lemma'] for r in compatible}),
                reading='whole_source_clause; no verb-government inference',all_source_tokens_preserved=True)

def execute(model,operation,context,question='',language='pl'):
    if operation=='repeat':return emit(model,context,language)
    if operation!='source_action':return None
    from field_sentence_generator_20261101 import generate as generate_from_state
    compound=generate_from_state(model,context,question,language)
    if compound is not None:return compound
    if action_question(question) is None:return None
    reading=action_clause(context,question)
    if reading is None:return dict(status='source_needs_clarification',output_verified=False,answer_language=language,
        answer=('I cannot confirm this reading. Specify the person and one source sentence.' if language=='en' else
                'Nie potwierdziłem odczytu. Wskaż osobę i jedno zdanie źródłowe.'),evidence_scope='provided_simple_clause')
    result=emit(model,reading['text'],language)
    result.update(status='source_action_answer' if result['output_verified'] else result['status'],source_reading=reading,
                  generation_method='source_state_plan_then_native_decoder',generator_version='source-state-plan/2',raw_autoregressive_fallback=False,
                  evidence=[reading['text']],evidence_scope='provided_simple_clause')
    return result
