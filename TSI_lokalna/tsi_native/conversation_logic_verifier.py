"""Proof-carrying checks of replies against explicit conversational evidence.

This verifier never generates/replaces an answer. Complete parsing is required;
unsupported scope, conditions and ambiguous references remain unconfirmed.
"""
import re,sqlite3
from functools import lru_cache
from pathlib import Path

W=Path(__file__).resolve().parent
WORD=r'[^\W\d_]+'
COLORS={'biały','czarny','czerwony','zielony','niebieski','żółty','fioletowy','pomarańczowy','różowy','szary','brązowy'}
UNKNOWN={'u','nie wiem','nie wiadomo','brak danych','brakuje danych','nie ma tej informacji w tekście','nie mam tej informacji'}
YES={'t','tak','prawda','to prawda','prawdziwe'}
NO={'f','nie','fałsz','to fałsz','fałszywe'}
UNSUPPORTED=re.compile(r'\b(?:jeżeli|jezeli|jeśli|jesli|gdyby|chyba|zawsze|nigdy|każd\w*|żaden|tylko|albo|lub|ponieważ|dlatego)\b|[;]',re.I)

def norm(text):return ' '.join(text.casefold().strip().strip('.!?').split())

class ConversationLogicVerifier:
    def __init__(self,logic):
        self.logic=logic
        self.db=sqlite3.connect((W/'data/entry_lexicon/forms.sqlite').resolve().as_uri()+'?mode=ro',uri=True,check_same_thread=False)

    @lru_cache(maxsize=8192)
    def lemma(self,word,pos):
        values={r[0] for r in self.db.execute('SELECT lemma FROM forms WHERE form=? AND pos=?',(word.casefold(),pos))}
        if len(values)>1:raise ValueError('Ambiguous word form: '+word)
        return next(iter(values)) if values else word.casefold()

    def parse_statement(self,text):
        original=text;text=text.strip().rstrip('.!?').strip()
        if not text or UNSUPPORTED.search(text):raise ValueError('Unsupported condition or quantifier')
        # Conversational yes/no openings are not truth labels of the remainder.
        text=re.sub(r'^(?:tak|nie),\s*','',text,flags=re.I)
        unknown=re.fullmatch(r'(?:nie wiem|nie wiadomo),?\s+czy\s+(.+)',text,re.I)
        if unknown:
            result=self.parse_statement(unknown[1]);result['polarity']='U';return result
        outer=re.fullmatch(r'(?:nie jest prawdą|to nieprawda),?\s+że\s+(.+)',text,re.I)
        if outer:
            result=self.parse_statement(outer[1]);result['polarity']=self.logic.solve('NOT '+result['polarity'])['text'];return result
        polarity='T'
        negative=list(re.finditer(r'\bnie\b',text,re.I))
        if negative:
            if len(negative)!=1:raise ValueError('Unresolved negation scope')
            index=negative[0].end();after=text[index:].strip().split()
            if not after:raise ValueError('Incomplete negation')
            is_verb=bool(self.db.execute('SELECT 1 FROM forms WHERE form=? AND pos=? LIMIT 1',(after[0].casefold(),'verb')).fetchone())
            if not is_verb:raise ValueError('Unresolved negation attachment')
            text=text[:negative[0].start()]+text[index:];text=' '.join(text.split());polarity='F'
        match=re.fullmatch(rf'({WORD})\s+(?:ma|posiada)\s+({WORD})\s+({WORD})',text,re.I)
        if match:
            owner,attribute,obj=match.groups();value=self.lemma(attribute,'adj')
            if value in COLORS:
                return dict(kind='color',key=(owner.casefold(),self.lemma(obj,'noun')),value=value,polarity=polarity,source=original)
        for order,pattern in enumerate((rf'({WORD})\s+({WORD})\s+(?:ma|posiada)\s+({WORD})',rf'({WORD}):\s*({WORD})\s+jest\s+({WORD})')):
            match=re.fullmatch(pattern,text,re.I)
            if match:
                if order==1:owner,obj,attribute=match.groups()
                else:attribute,obj,owner=match.groups()
                value=self.lemma(attribute,'adj')
                if value in COLORS:
                    return dict(kind='color',key=(owner.casefold(),self.lemma(obj,'noun')),value=value,polarity=polarity,source=original)
        match=re.fullmatch(rf'({WORD})\s+(?:ma|posiada)\s+({WORD})',text,re.I)
        if match:return dict(kind='exists',key=(match[1].casefold(),self.lemma(match[2],'noun')),value=True,polarity=polarity,source=original)
        match=re.fullmatch(rf'({WORD})\s+({WORD})\s+jest\s+({WORD})',text,re.I)
        if match:
            obj,owner,attribute=match.groups();value=self.lemma(attribute,'adj')
            if value in COLORS:return dict(kind='color',key=(self.lemma(owner,'name'),self.lemma(obj,'noun')),value=value,polarity=polarity,source=original)
        match=re.fullmatch(r'(?:nowa|aktualna) godzina (.+?) to (\d{1,2}:\d{2})',text,re.I)
        if match:
            if polarity!='T':raise ValueError('Unresolved negated time update')
            return dict(kind='time',key=self.event_key(match[1]),value=self.valid_time(match[2]),time_role='update',polarity='T',source=original)
        match=re.fullmatch(r'(.+?)\s+(jest|było|była|był)\s+o\s+(\d{1,2}:\d{2})',text,re.I)
        if match:
            if polarity!='T':raise ValueError('Unresolved negated time event')
            return dict(kind='time',key=self.event_key(match[1]),value=self.valid_time(match[3]),time_role='current' if match[2].casefold()=='jest' else 'past',polarity='T',source=original)
        if ',' in text or re.search(r'\b(?:ale|że|czy)\b',text,re.I):raise ValueError('Unresolved compound sentence')
        if re.search(r'\b(?:ma|posiada|jest|był|była|było|godzina|kolor)\b',text,re.I):
            raise ValueError('A factual relation was not fully parsed')
        # Exact atomic statements support arbitrary vocabulary; word order is
        # preserved, so swapping people is never a bag-of-words equivalence.
        return dict(kind='atomic',key=norm(text),value=True,polarity=polarity,source=original)

    def event_key(self,text):
        words=text.split()
        if not words or len(words)>3:raise ValueError('Ambiguous event identity')
        return tuple(self.lemma(word,'noun' if i==0 else 'name') for i,word in enumerate(words))

    @staticmethod
    def valid_time(value):
        hour,minute=map(int,value.split(':'))
        if hour>23 or minute>59:raise ValueError('Invalid time')
        return f'{hour:02}:{minute:02}'

    def parse_query(self,question):
        text=question.strip().rstrip('.!?').strip()
        match=re.fullmatch(rf'Jaki kolor ma\s+({WORD}),?\s+który posiada\s+({WORD})',text,re.I)
        if match:return dict(kind='color',key=(match[2].casefold(),self.lemma(match[1],'noun')))
        match=re.fullmatch(rf'Podaj kolor przedmiotu,?\s+który ma\s+({WORD})',text,re.I)
        if match:return dict(kind='color_owner',owner=match[1].casefold())
        match=re.fullmatch(rf'(?:jakiego koloru jest|jaki kolor ma)\s+({WORD})\s+({WORD})',text,re.I)
        if match:return dict(kind='color',key=(self.lemma(match[2],'name'),self.lemma(match[1],'noun')))
        match=re.fullmatch(r'o której (?:jest\s+)?(?:teraz\s+)?(.+)',text,re.I)
        if match:return dict(kind='current_time',key=self.event_key(match[1]))
        match=re.fullmatch(r'jaka (?:jest|była) (?:nowa|aktualna|poprzednia) godzina (.+)',text,re.I)
        if match:return dict(kind='previous_time' if 'poprzednia' in text.casefold() else 'current_time',key=self.event_key(match[1]))
        match=re.fullmatch(r'czy\s+(.+)',text,re.I)
        if match:return dict(kind='claim',claim=self.parse_statement(match[1]))
        match=re.fullmatch(r'Oceń zdanie [„"](.+)[”"](?:\.\s*Podaj T, F lub U)?',text,re.I)
        if match:return dict(kind='claim',claim=self.parse_statement(match[1]))
        raise ValueError('Question is outside the grounded verification grammar')

    def inspect(self,context,question,reply,termination='model_eos'):
        proof=[];facts=[]
        try:
            query=self.parse_query(question)
            # Do not split decimals/abbreviations into fabricated statements.
            if re.search(r'\b\w{1,3}\.(?=\s+[a-ząćęłńóśźż])|\d\.\d',context):raise ValueError('Ambiguous sentence boundary')
            for match in re.finditer(r'[^.!?\n]+(?:[.!?]|$)',context):
                body=match[0].strip()
                if not body:continue
                fact=self.parse_statement(body);fact.update(index=len(facts),span=[match.start(),match.end()]);facts.append(fact)
            if not facts:raise ValueError('No explicit conversational evidence')
            if query['kind']=='color_owner':
                objects={f['key'][1] for f in facts if f['kind'] in ('color','exists') and f['key'][0]==query['owner']}
                if len(objects)!=1:raise ValueError('Object identity requires clarification')
                query=dict(kind='color',key=(query['owner'],next(iter(objects))))
            if termination!='model_eos':raise ValueError('Response was not completed')
            if query['kind']=='claim':
                target=query['claim'];selected=[f for f in facts if f['kind']==target['kind'] and f['key']==target['key'] and f['value']==target['value']]
                if not selected:return self.report('U','No explicit evidence for the requested proposition',facts,proof,query)
                values={f['polarity'] for f in selected};proof=[f['index'] for f in selected]
                if 'T' in values and 'F' in values:return self.report('U','conflicting_evidence',facts,proof,query)
                truth='T' if 'T' in values else 'F' if 'F' in values else 'U'
                if target['polarity']=='F':truth=self.logic.solve('NOT '+truth)['text']
                value=norm(reply);claim='T' if value in YES else 'F' if value in NO else 'U' if value in UNKNOWN else None
                if claim is None:raise ValueError('Answer meaning is not a single supported logical claim')
                # U denotes missing knowledge, so an honest U reply is checked
                # as agreement with evidence status, not as U EQUIV U.
                return self.finish(claim==truth,facts,proof,query,expected=truth)
            kind='time' if query['kind'].endswith('_time') else query['kind']
            selected=[f for f in facts if f['kind']==kind and f['key']==query['key']]
            if kind=='color':
                positive=[f for f in selected if f['polarity']=='T'];negative={f['value'] for f in selected if f['polarity']=='F'}
                values={f['value'] for f in positive}
                if values&negative:return self.report('U','conflicting_evidence',facts,[f['index'] for f in selected],query)
                if len(values)>1:return self.report('U','ambiguous_object_identity',facts,[f['index'] for f in selected],query)
                expected=next(iter(values)) if values else None;proof=[f['index'] for f in positive]
            else:
                selected=[f for f in selected if f['polarity']=='T']
                if len({f['value'] for f in selected if f['time_role']=='current'})>1 and not any(f['time_role']=='update' for f in selected):
                    return self.report('U','conflicting_current_times',facts,[f['index'] for f in selected],query)
                if query['kind']=='current_time':
                    chosen=selected[-1] if selected and selected[-1]['time_role']!='past' else None
                else:
                    chosen=selected[-2] if len(selected)>=2 else selected[0] if selected and selected[0]['time_role']=='past' else None
                expected=chosen['value'] if chosen else None;proof=[chosen['index']] if chosen else []
            value=norm(reply)
            if expected is None:return self.report('U','No explicit value for the requested relation',facts,proof,query)
            if value in UNKNOWN:return self.report('U','model_did_not_answer_known_fact',facts,proof,query,expected=expected)
            if kind=='color' and re.fullmatch(WORD,value):
                return self.finish(self.lemma(value,'adj')==expected,facts,proof,query,expected=expected)
            if kind=='time' and re.fullmatch(r'\d{1,2}:\d{2}',value):
                return self.finish(self.valid_time(value)==expected,facts,proof,query,expected=expected)
            statement=self.parse_statement(reply)
            if statement['kind']!=kind or statement['key']!=query['key']:
                raise ValueError('Answer relation is not fully grounded in the question')
            return self.finish(statement['value']==expected and statement['polarity']=='T',facts,proof,query,expected=expected)
        except ValueError as error:
            return self.report('U',str(error),facts,proof,locals().get('query'))

    def finish(self,agrees,facts,proof,query,**extra):
        decision=self.logic.solve('T AND '+('T' if agrees else 'F'))
        return self.report(decision['text'],'grounded_reply_matches_evidence' if agrees else 'reply_contradicts_evidence',facts,proof,query,
                           operator_trace=decision['trace'],module_called=True,**extra)

    @staticmethod
    def report(state,reason,facts,proof,query,**extra):
        return dict(state=state,scope='explicit_conversation_facts',reason=reason,query=query,
                    parsed_facts=len(facts),proof=[dict(source=facts[i]['source'],span=facts[i]['span']) for i in proof],
                    source_truth_assumed=True,answer_replaced=False,**extra)
