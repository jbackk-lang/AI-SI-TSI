"""Return partial source matches without pretending to have solved the question."""
def partial_evidence(sents,question):
    from si_docs import lemma_sets,GENERIC,match
    query=[terms for terms,word in lemma_sets(question) if len(word)>=3 and not terms&GENERIC]
    ranked=[]
    for citation,sentence in sents:
        terms=lemma_sets(sentence);score=sum(any(match(q,s) for s,_ in terms) for q in query)
        if score:ranked.append((score,citation,sentence))
    ranked.sort(key=lambda r:-r[0]);return [{'citation':c,'sentence':s} for _,c,s in ranked[:3]]
