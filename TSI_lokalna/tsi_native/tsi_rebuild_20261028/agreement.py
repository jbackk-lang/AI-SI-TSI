"""Protected agreement matrices using TSI's SQLite forms, without Morfeusz."""
import hashlib
import json
from pathlib import Path
import torch
from torch import nn
from .inflections import InflectionLexicon
from .noun_phrase import QuantityRules
from .verb_forms import VerbForms


class AgreementIssue(Exception):
    def __init__(self,status,field,reason,**details):
        self.result=dict(status=status,text='',field=field,reason=reason,**details)


class Agreement(nn.Module):
    def __init__(self,lexicon=None):
        super().__init__();self.path=Path(__file__).parent/'data/grammar/agreement.json'
        raw=self.path.read_bytes();self.digest=hashlib.sha256(raw).hexdigest();self.rules=json.loads(raw)
        self.rule_state=hashlib.sha256(json.dumps(self.rules,sort_keys=True).encode()).hexdigest()
        self.cases=tuple(self.rules['cases']);self.verbs=tuple(self.rules['valency']);self.lexicon=lexicon
        government=torch.tensor([[int(spec['case']==case) for case in self.cases] for spec in self.rules['valency'].values()],dtype=torch.long)
        negation=torch.tensor([[int(target==self.rules['negated_case'].get(source,source)) for target in self.cases] for source in self.cases],dtype=torch.long)
        person=torch.tensor([[min(a,b) for b in (1,2,3)] for a in (1,2,3)],dtype=torch.long)
        self.register_buffer('government',government);self.register_buffer('negation',negation);self.register_buffer('person_merge',person)
        self.quantities=QuantityRules();self.verb_forms=VerbForms()
        self.reference={name:value.clone() for name,value in self.named_buffers()}

    def verify(self):
        self.quantities.verify();self.verb_forms.verify()
        if hashlib.sha256(self.path.read_bytes()).hexdigest()!=self.digest:raise RuntimeError('Grammar rule file changed')
        if hashlib.sha256(json.dumps(self.rules,sort_keys=True).encode()).hexdigest()!=self.rule_state:raise RuntimeError('Protected grammar definitions changed')
        if tuple(self.rules['cases'])!=self.cases or tuple(self.rules['valency'])!=self.verbs:raise RuntimeError('Grammar index order changed')
        for name,value in self.named_buffers():
            if not torch.equal(value,self.reference[name].to(value.device)):raise RuntimeError('Protected grammar matrix changed: '+name)
        return True

    def _problem(self,status,field,reason,**details):raise AgreementIssue(status,field,reason,**details)

    def _one_form(self,rows,field):
        values=sorted({r['form'] for r in rows})
        if not values:self._problem('needs_inflection_data',field,'no_matching_form')
        if len(values)>1:self._problem('needs_clarification',field,'multiple_forms',candidates=values)
        return values[0]

    def _subject(self,value,lexicon,number=None,coordinated=False):
        if isinstance(value,dict):
            try:
                surface,rows=self._object(value,lexicon,'nom',None if 'quantity' in value else number)
            except AgreementIssue as issue:
                issue.result['field']=issue.result['field'].replace('object','subject',1)
                raise
            markers=[r for r in rows if r.get('kind')=='quantity_agreement']
            if markers:
                grammatical_number=markers[0]['number']
                if grammatical_number is None:self._problem('needs_clarification','subject','quantity_agreement_ambiguous')
                if number is not None and number!=grammatical_number:self._problem('needs_clarification','subject','number_conflicts_with_quantity_agreement',expected_number=grammatical_number)
            else:
                numbers={r['features']['number'] for r in rows if r.get('features',{}).get('pos')=='subst'}
                if len(numbers)!=1:self._problem('needs_clarification','subject','number_ambiguous')
                grammatical_number=next(iter(numbers))
            return surface,grammatical_number,3,rows
        if not isinstance(value,str) or not value:self._problem('needs_data','subject','subject_form_required')
        analyses=[r for r in lexicon.analyse(value) if r['features']['pos'] in ('subst','ppron12','ppron3') and r['features'].get('case')=='nom']
        exact=[r for r in analyses if r['form']==value]
        analyses=exact or analyses
        if not analyses:self._problem('needs_inflection_data','subject','unknown_nominative',value=value)
        if number is not None:
            regenerated=[]
            for row in analyses:
                features={'gender':row['features']['gender']} if 'gender' in row['features'] else {}
                regenerated+=lexicon.lookup(row['lemma'],lexeme=row['lexeme'],pos=row['features']['pos'],case='nom',number=number,**features)
            analyses=regenerated
        if not analyses:self._problem('needs_inflection_data','subject','number_form_missing')
        agreements={(r['features']['number'],int(r['features'].get('person',3))) for r in analyses}
        if len(agreements)!=1:
            persons={p for n,p in agreements}
            if coordinated and len(persons)==1:
                # Coordination is plural regardless of an individual member's
                # ambiguous number; preserve the unresolved lexical analyses.
                number=None;person=next(iter(persons))
            else:self._problem('needs_clarification','subject','number_or_person_ambiguous',candidates=sorted(agreements))
        else:number,person=next(iter(agreements))
        surface=self._one_form(analyses,'subject')
        return surface,number,person,analyses

    def _object(self,value,lexicon,case,number=None,lexeme=None):
        if isinstance(value,dict):
            if set(value)-{'lemma','adjectives','number','lexeme','quantity','collective'} or 'lemma' not in value:raise ValueError('Unknown noun-phrase field')
            requested_number=value.get('number',number);requested_lexeme=value.get('lexeme',lexeme)
            if number is not None and requested_number!=number:self._problem('needs_clarification','object','conflicting_number_instructions')
            if lexeme is not None and requested_lexeme!=lexeme:self._problem('needs_clarification','object','conflicting_lexeme_instructions')
            if requested_number not in (None,'sg','pl'):raise ValueError('Invalid noun-phrase number')
            if 'collective' in value and 'quantity' not in value:raise ValueError('Collective selection requires a quantity')
            if 'quantity' in value:
                phrase=self.quantities.phrase(lexicon,value,case,requested_number,requested_lexeme);rows=[]
            else:
                noun,rows=self._object(value['lemma'],lexicon,case,requested_number,requested_lexeme)
                from .noun_phrase import adjective_phrase
                phrase=adjective_phrase(lexicon,noun,rows,value.get('adjectives',[]))
            if phrase['status']!='prepared':
                details={k:v for k,v in phrase.items() if k not in ('status','field','reason')}
                self._problem(phrase['status'],phrase['field'],phrase['reason'],**details)
            if 'quantity' in phrase:
                phrase['evidence'].append(dict(kind='quantity_agreement',number=phrase['agreement_number'],gender=phrase['agreement_gender'],quantity=phrase['quantity']))
            return phrase['form'],rows+phrase['evidence']
        if not isinstance(value,str) or not value:self._problem('needs_data','object','object_form_required')
        analyses=[r for r in lexicon.analyse(value) if r['features']['pos']=='subst']
        exact=[r for r in analyses if r['form']==value]
        analyses=exact or analyses
        if lexeme:analyses=[r for r in analyses if r['lexeme']==lexeme]
        if not analyses:self._problem('needs_inflection_data','object','unknown_noun',value=value)
        nominative=[r for r in analyses if r['features'].get('case')=='nom']
        if number is None:
            already_matching=[r for r in analyses if r['features'].get('case')==case]
            choices={r['features'].get('number') for r in (already_matching or nominative or analyses)}
            if len(choices)!=1:self._problem('needs_clarification','object','number_ambiguous',candidates=sorted(choices))
            number=next(iter(choices))
        rows=[]
        for lemma,lexeme_id in sorted({(r['lemma'],r['lexeme']) for r in analyses}):
            rows+=lexicon.lookup(lemma,lexeme=lexeme_id,pos='subst',number=number,case=case)
        return self._one_form(rows,'object'),rows

    def prepare(self,data,*,number=None,person=None,negative=False,tense='present',mood='indicative',gender=None,aspect=None,predicate_lexeme=None,object_case=None,object_number=None,object_lexeme=None):
        self.verify()
        if not isinstance(data,dict) or set(data)-{'subject','predicate','object'}:raise ValueError('Subject, predicate and optional object are supported')
        if not isinstance(negative,bool):raise ValueError('Negation must be an explicit boolean')
        if number not in (None,'sg','pl') or object_number not in (None,'sg','pl'):raise ValueError('Invalid number')
        if person is not None and str(person) not in ('1','2','3'):raise ValueError('Invalid person')
        if object_case is not None and object_case not in self.cases:raise ValueError('Invalid object case')
        try:
            for field in ('subject','predicate'):
                if not data.get(field):self._problem('needs_data',field,'required_field_missing')
            lexicon=self.lexicon or InflectionLexicon()
            subjects=data['subject'] if isinstance(data['subject'],list) else [data['subject']]
            if not subjects:self._problem('needs_data','subject','empty_subject_list')
            if len(subjects)>1 and number=='sg':self._problem('needs_clarification','subject','coordinated_subject_is_plural')
            subject_rows=[self._subject(v,lexicon,number if len(subjects)==1 else None,coordinated=len(subjects)>1) for v in subjects]
            resolved_person=subject_rows[0][2]
            for item in subject_rows[1:]:resolved_person=int(self.person_merge[resolved_person-1,item[2]-1])
            if person is not None and int(person)!=resolved_person:self._problem('needs_clarification','predicate','person_conflicts_with_subject',expected_person=resolved_person)
            resolved_number='pl' if len(subjects)>1 else subject_rows[0][1]
            surfaces=[r[0] for r in subject_rows]
            subject=surfaces[0] if len(surfaces)==1 else ', '.join(surfaces[:-1])+' i '+surfaces[-1]
            subject=subject[:1].upper()+subject[1:]
            lemma=data['predicate']
            if not isinstance(lemma,str):raise ValueError('Predicate lemma must be text')
            gender_sets=[]
            for item in subject_rows:
                markers=[r for r in item[3] if r.get('kind')=='quantity_agreement']
                values={r['features']['gender'] for r in item[3] if r.get('features',{}).get('pos') in ('subst','ppron12','ppron3') and 'gender' in r['features']}
                gender_sets.append({markers[0]['gender']} if markers else values)
            if len(gender_sets)==1:genders=gender_sets[0]
            elif any(g=={'m1'} for g in gender_sets):genders={'m1'}
            elif all(g=={'f'} for g in gender_sets):genders={'f'}
            else:genders={'m1','f'}
            if gender is not None:
                if gender not in ('m1','m2','m3','f','n'):raise ValueError('Invalid gender')
                if gender not in genders:self._problem('needs_clarification','subject','gender_conflicts_with_subject',expected_genders=sorted(genders))
                genders={gender}
            verb=self.verb_forms.prepare(lexicon,lemma,resolved_number,resolved_person,genders,tense=tense,mood=mood,aspect=aspect,lexeme=predicate_lexeme)
            if verb['status']!='prepared':return {**verb,'text':'','native_morphology_engine_used':False}
            verb_rows=verb['evidence'];predicate=verb['form']
            spec=self.rules['valency'].get(lemma)
            if spec and spec.get('reflexive'):predicate+=' się'
            if negative:predicate='nie '+predicate
            forms=dict(subject=subject,predicate=predicate);case=None;object_rows=[]
            if 'object' in data:
                if object_case is not None:
                    if spec is not None:
                        base=spec['case'];permitted={base}
                        if negative:permitted.add(self.rules['negated_case'].get(base,base))
                        if object_case not in permitted:self._problem('needs_clarification','object','requested_case_conflicts_with_selected_frame',expected_cases=sorted(c for c in permitted if c))
                        case=base
                    else:case=object_case
                elif lemma not in self.verbs:self._problem('needs_grammar_rule','object','unknown_verb_government',predicate=lemma)
                else:
                    row=self.government[self.verbs.index(lemma)]
                    if not row.any():self._problem('needs_clarification','object','no_direct_object_in_selected_frame',predicate=lemma)
                    case=self.cases[int(row.argmax())]
                case_before=case
                if negative:
                    row=torch.tensor([int(c==case) for c in self.cases],device=self.negation.device)
                    case=self.cases[int((row@self.negation).argmax())]
                forms['object'],object_rows=self._object(data['object'],lexicon,case,object_number,object_lexeme)
            else:case_before=None
            return dict(status='prepared',data=forms,agreement=dict(number=resolved_number,person=resolved_person,tense=verb['tense'],mood=mood),
                object_case=case,object_case_before_negation=case_before,negative=negative,
                evidence=dict(subject=[r[3] for r in subject_rows],predicate=verb_rows,object=object_rows),
                grammar_sha256=self.digest,native_morphology_engine_used=False)
        except AgreementIssue as issue:return {**issue.result,'native_morphology_engine_used':False}
