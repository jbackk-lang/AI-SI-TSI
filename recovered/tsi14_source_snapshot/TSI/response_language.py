"""Language selection for generated response wording; source text is never translated implicitly."""
import re

PAIRS={
'Ta informacja została odrzucona.':'This information has been rejected.',
'Potrzebuję potwierdzenia tej informacji.':'I need confirmation of this information.',
'Przeczytałem tekst. Możesz o niego zapytać albo poprosić o skrót lub zmianę.':'I have read the text. You can ask a question about it.',
'Tak — podany tekst to potwierdza.':'Yes — the source text confirms this.',
'Nie — podany tekst temu zaprzecza.':'No — the source text contradicts this.',
'Podany tekst nie rozstrzyga tej informacji.':'The source text does not establish this information.',
'Tekst zawiera sprzeczne informacje o tej zależności.':'The source text contains conflicting information about this relationship.',
'Podaj tekst, który mam zmienić.':'Please provide the text you want me to revise.',
'Nie mam zapisanej notatki na ten temat. Co chcesz zapamiętać?':'I have no saved note about this topic. What would you like me to remember?',
'Nie znajduję w podanym tekście fragmentu odpowiadającego na to pytanie. Wskaż, o który fragment chodzi, albo podaj dodatkowe informacje.':'I cannot find a passage answering this question in the supplied text. Point to the relevant passage or provide more information.',
'Czekam na treść do poprzedniego polecenia. Wklej ją albo napisz „nowy temat”.':'I am waiting for the content for the previous instruction. Paste it or enter “nowy temat” to start a new topic.',
'Wynik znajduje się w szczegółach.':'The result is available in Data and details.',
'Zapisano: ':'Saved: ','Znaleziono wpisów: ':'Matching entries: ','W podanym tekście:':'In the supplied text:',
'Nie znalazłem pasującego wpisu w pamięci.':'I found no matching entry in memory.',
'Nie wykryłem problemów w zakresie sprawdzanych reguł zapisu.':'I found no issues within the writing rules checked.',
'Nie potwierdzono pełnego działania i wszystkich ról liczb.':'I could not confirm the complete operation and every number role.',
'Polecenie zawiera negację; nie potwierdzono działania, które wolno wykonać.':'The instruction contains a negation; I could not confirm which operation may be performed.',
'Podano alternatywę lub warunek zamiast jednego planu.':'The instruction gives an alternative or condition instead of a single plan.',
'Dzielnik wynosi zero. Podaj niezerowy dzielnik.':'The divisor is zero. Provide a nonzero divisor.',
}
BY_INTENT={
'missing_evidence':'I do not have a source establishing the requested information. Specify what the question refers to and provide the relevant text using Read: ….',
'greeting':'Hello! How can I help?',
'acknowledge':'You are welcome. We can continue or start a new topic.',
'reset':'Let us start a new topic. What would you like to discuss?',
'capabilities':'I can summarise supplied text, organise it into points, prepare a message and revise it. I can save and search notes and use documents, date tools and mathematics tools. Tell me what you want to achieve.',
'unsupported':'I cannot yet carry out this request. I can work with supplied text, prepare a message from its content, organise tasks, or search saved notes. Try “Read: …” with a short source text.',
'compose':'I cannot yet generate this kind of text independently. Provide a draft so I can shorten it, organise it into points, or apply specified edits.',
'explain_topic':'I need source material to explain this topic reliably. Provide it using “Read: …”, then ask a question about the text.',
}

def localize(result,language):
    if language not in ('pl','en'):raise ValueError('Response language must be pl or en.')
    result=dict(result);answer=str(result.get('answer',''));original=answer
    if result.get('answer_language')==language:
        result['response_language']=language;result['response_language_status']='localized';return result
    intent=result.get('dialogue',{}).get('intent')
    context=result.get('context_transformer')
    if context:
        state=context['state'];conflict='sprzeczn' in answer.lower() or 'conflicting' in answer.lower()
        english={'T':'Yes — the source text confirms this.','F':'No — the source text contradicts this.','U':'The source text contains conflicting information about this relationship.' if conflict else 'The source text does not establish this information.'}
        polish={v:k for k,v in PAIRS.items()}
        first=english[state] if language=='en' else polish[english[state]]
        if context.get('answer_kind')=='entity_list':
            first=context.get('answer','') if state=='T' else (english['U'] if language=='en' else polish[english['U']])
        if context.get('language')==language and context.get('answer'):first=context['answer']
        evidence=result.get('evidence',[])
        answer=first+('' if not evidence else '\n'+'\n'.join('„'+str(v)+'”' for v in evidence))
        context=dict(context,answer=first,language=language);result['context_transformer']=context
    elif language=='en':
        if result.get('conversation_acts'):
            from conversation_intents import EN
            answer='\n'.join(EN[k] for k in result['conversation_acts'])
        elif intent=='help':
            answer='TSI help\nProvide a short source: Read: Anna has a telescope.\nAsk: Does Anna have a telescope?\nArithmetic: Add 3 to 4.\nTwo steps: Multiply 3 by 4, then subtract 2.\nUse Help and examples for the other tools and their supported command syntax.'
        elif answer.startswith('Jestem TSI.'):
            answer='I am TSI. I can help with calculations, supported text tasks, documents, memory, sources and dates. Choose a mode or provide a short source with “Read: …”.'
        elif intent in BY_INTENT:answer=BY_INTENT[intent]
        elif intent in ('summary','list','plan','message') and result.get('dialogue'):
            # These operations deliberately preserve supplied content; a UI preference
            # is not evidence that a translation of arbitrary text is supported.
            answer='Prepared from your text (original language preserved):\n'+answer
        else:
            for pl,en in sorted(PAIRS.items(),key=lambda item:-len(item[0])):
                if answer==pl or answer.startswith(pl+'\n') or pl.endswith(': ') and answer.startswith(pl):
                    answer=en+answer[len(pl):];break
            # Keep equations, code, names, source quotations and numeric values intact.
            if answer==original and re.search(r'[ąćęłńóśźż]|\b(?:Nie|Podaj|Brakuje|Odczytane|Rozpoznano|Wartość|Wynik|Rozwiązania)\b',answer):
                evidence=result.get('evidence',[])
                if evidence and all(isinstance(v,str) for v in evidence):
                    answer='The relevant source passages are:\n'+'\n'.join('„'+v+'”' for v in evidence)
                elif not result.get('records'):
                    answer='I cannot yet formulate this response in English. The original result is preserved in Data and details.'
                    result['response_language_status']='unavailable'
    elif language=='pl' and intent=='context' and answer=='I have read the text. You can ask a question about it.':
        answer='Przeczytałem tekst. Możesz o niego zapytać albo poprosić o skrót lub zmianę.'
    if answer!=original:result['response_original']=original
    result['answer']=answer;result['response_language']=language
    result.setdefault('response_language_status','source_preserved' if intent in ('summary','list','plan','message') else 'localized')
    return result
