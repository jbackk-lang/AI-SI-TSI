"""Simple copular adjective clauses with explicit number/gender agreement."""
def frames(tokens,analyses,verb,removed,slot,neg,source,morph,fold):
 positions=[i for i in range(len(tokens)) if i not in removed]
 if len(positions)!=(1 if slot=='actor' else 2):return []
 out=[]
 for at in positions:
  for adj in analyses[at]:
   if adj.get('kind')!='adj' or adj.get('case')!='nom':continue
   others=[i for i in positions if i!=at]
   subjects=[None] if slot=='actor' else morph.noun_options(' '.join(tokens[i] for i in others),'nom')
   for subject in subjects:
    if subject and (not morph.grammar.subject_agrees(subject,verb) or not morph.grammar.agreement(subject,adj)['compatible']):continue
    if subject is None and adj.get('number')!=verb.get('number'):continue
    assignments=[]
    if subject:assignments.append(dict(role='actor',surface=subject['surface'],lemma=subject['lemma'],case='nom',number=subject['number'],gender=subject['gender'],source=subject['source'],modifiers=subject.get('modifiers',[])))
    assignments.append(dict(role='object',surface=tokens[at],lemma=adj['lemma'],case='nom',number=adj['number'],gender=adj['gender'],source=adj['source'],modifiers=[]))
    out.append(dict(actor=fold(subject['lemma']) if subject else '*',action='byc',action_lemma='być',object=fold(adj['lemma']),actor_number=subject['number'] if subject else '',object_number=adj['number'],negated=neg,tense=verb.get('tense','present'),aspect=verb.get('aspect',''),source=source,question_slot=slot,case_assignments=assignments,rule_trace=dict(predicate_type='adjectival',agreement_checked=True),role_modifiers={}))
 return out
