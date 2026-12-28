"""Read explicit coordinated clauses without discarding connectors or tails.

Every clause must pass the existing case/valency reader. Ellipsis, alternatives,
relative clauses and unparsed branches remain unresolved as a whole sentence.
"""
import re,json
from dataclasses import asdict
from sentence_boundaries import split_sentences
from linguistic_entity_context import ContextualMorphology,merge_entity_context

_LINK=re.compile(r'(?:,\s*|\s+)(i|oraz|ale|a|bo|ponieważ|poniewaz|gdyż|gdyz|więc|wiec|dlatego)\s+',re.I)

def clause_plan(sentence):
    if sentence.rstrip().endswith('?') or re.match(r'(?i)\s*(jeśli|jesli|jeżeli|jezeli)\b',sentence):return None
    links=list(_LINK.finditer(sentence))
    if not links or len(links)>15:return None
    # Quoted/parenthetical connectives need a syntax-aware nested reader.
    if any(c in sentence for c in '„”"()[]'):return None
    clauses=[];connectors=[];start=0
    for match in links:
        part=sentence[start:match.start()].strip(' ,;')
        if not part:return None
        clauses.append(part);connectors.append(match[1].casefold());start=match.end()
    last=sentence[start:].strip(' ,;.!')
    if not last:return None
    clauses.append(last)
    return clauses,connectors

def analyze_document(text,morphology,entity_context,parse,key):
    entities=merge_entity_context(entity_context,[]);frames=[];unparsed=[];relations=[];groups=[]
    sentences=split_sentences(text)
    for sentence in sentences[:40]:
        frame,reason=parse(sentence,morphology=ContextualMorphology(morphology,entities))
        if frame:
            frames.append(frame);entities=merge_entity_context(entities,[asdict(frame)]);continue
        plan=clause_plan(sentence)
        if plan is None:
            unparsed.append(dict(text=sentence,reason=reason));continue
        clauses,connectors=plan;local_entities=merge_entity_context(entities,[]);local=[];failure=None
        for clause in clauses:
            item,why=parse(clause,morphology=ContextualMorphology(morphology,local_entities))
            if item is None:failure=dict(clause=clause,reason=why);break
            local.append(item);local_entities=merge_entity_context(local_entities,[asdict(item)])
        if failure:
            # No partial facts from an incompletely understood compound.
            unparsed.append(dict(text=sentence,reason='Nie odczytano wszystkich członów zdania.',detail=failure));continue
        offset=len(frames);frames.extend(local);entities=local_entities
        groups.append(dict(source=sentence,clauses=clauses,connectors=connectors,frame_indices=list(range(offset,offset+len(local)))))
        for index,connector in enumerate(connectors):
            kind='cause' if connector in ('bo','ponieważ','poniewaz','gdyż','gdyz','więc','wiec','dlatego') else 'contrast' if connector=='ale' else 'conjunction'
            left,right=offset+index,offset+index+1
            if connector in ('bo','ponieważ','poniewaz','gdyż','gdyz'):left,right=right,left
            relations.append(dict(kind=kind,source_index=left,target_index=right,connector=connector))
    conflicts=[]
    for i,a in enumerate(frames):
        for b in frames[i+1:]:
            if key(a)==key(b) and a.negated!=b.negated:conflicts.append([a.source,b.source])
    return dict(frames=[asdict(f) for f in frames],unparsed=unparsed,conflicts=conflicts,
        complete=not unparsed and len(sentences)<=40,scope='bounded_relational_frames_v2',
        provenance='user_text',entity_context=entities,relations=relations,compound_groups=groups,
        original_text=text,omitted_sentences=max(0,len(sentences)-40))

def relation_signatures(analysis):
    ignored={'source','case_assignments','rule_trace'}
    def signature(index):return json.dumps({k:v for k,v in analysis['frames'][index].items() if k not in ignored},ensure_ascii=False,sort_keys=True)
    result=[]
    for edge in analysis.get('relations',[]):
        a,b=signature(edge['source_index']),signature(edge['target_index'])
        if edge['kind']=='conjunction':a,b=sorted((a,b))
        result.append((edge['kind'],a,b))
    return sorted(result)

def compose_multiple(composer,source,analysis):
    pieces=[];covered=[]
    for group in analysis.get('compound_groups',[]):
        local=[]
        for index in group['frame_indices']:
            frame=analysis['frames'][index]
            candidate=composer.compose(frame['source'],entity_context=analysis['entity_context'])
            if candidate.get('status')!='generated':return dict(status='fallback',reason='compound_clause_not_generated',clause_results=local+[candidate])
            local.append(candidate);covered.append(index)
        value=local[0]['sentence'].rstrip('.!?')
        for connector,item in zip(group['connectors'],local[1:]):
            clause=item['sentence'].rstrip('.!?')
            # Retain the capitalized subject; do not lowercase proper names.
            value+=(' ' if connector in ('i','oraz') else ', ')+connector+' '+clause
        pieces.append(dict(text=value+'.',parts=local))
    for index,frame in enumerate(analysis['frames']):
        if index in covered:continue
        candidate=composer.compose(frame['source'],entity_context=analysis['entity_context'])
        if candidate.get('status')!='generated':return dict(status='fallback',reason='document_clause_not_generated',clause_result=candidate)
        pieces.append(dict(text=candidate['sentence'],parts=[candidate]))
    candidate=' '.join(piece['text'] for piece in pieces)
    audit=composer.meaning.audit(source,candidate)
    proposed=audit['candidate_matrix']
    if audit['state']!='supported' or len(proposed['frames'])!=len(analysis['frames']) or relation_signatures(proposed)!=relation_signatures(analysis):
        return dict(status='fallback',reason='compound_relation_or_coverage_changed',audit=audit)
    return dict(status='generated',sentence=candidate,source=source,clause_results=pieces,
        scope='learned_phrase_order_with_preserved_clause_relations',
        timdr_control=dict(active=True,method='matrix_verified_multi_clause_generation',weights_changed=False),
        model_id=composer.meta['model_id'])
