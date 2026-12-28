"""Noun modifiers agree with the selected noun's case, number and gender."""
import hashlib
import json
from pathlib import Path
import torch
from torch import nn


def adjective_phrase(lexicon,noun,noun_rows,adjectives):
    if not isinstance(adjectives,list) or any(not isinstance(a,str) or not a for a in adjectives):raise ValueError('Adjective lemmas must be a list of nonempty strings')
    candidates=[];evidence=[];missing=[]
    signatures=sorted({(r['features']['number'],r['features']['case'],r['features']['gender']) for r in noun_rows})
    for number,case,gender in signatures:
        words=[];selected=[]
        for lemma in adjectives:
            rows=lexicon.lookup(lemma,pos='adj',number=number,case=case,gender=gender,degree='pos')
            forms=sorted({r['form'] for r in rows})
            if len(forms)!=1:
                missing.append(dict(lemma=lemma,number=number,case=case,gender=gender,candidates=forms));break
            words.append(forms[0]);selected.extend(rows)
        else:
            candidates.append(' '.join(words+[noun]));evidence.extend(selected)
    distinct=sorted(set(candidates))
    if missing:return dict(status='needs_inflection_data',field='object.adjectives',reason='modifier_form_not_unique',details=missing)
    if len(distinct)!=1:return dict(status='needs_clarification',field='object',reason='modifier_agreement_ambiguous',candidates=distinct)
    return dict(status='prepared',form=distinct[0],evidence=evidence)


class QuantityRules(nn.Module):
    def __init__(self):
        super().__init__();self.path=Path(__file__).parent/'data/grammar/quantity.json'
        raw=self.path.read_bytes();self.digest=hashlib.sha256(raw).hexdigest();self.rules=json.loads(raw);self.cases=tuple(self.rules['cases'])
        self.rule_state=json.dumps(self.rules,sort_keys=True)
        matrix=torch.zeros(2,7,7,dtype=torch.long)
        for i in range(7):matrix[0,i,i]=1;matrix[1,i,self.cases.index('gen')]=1
        self.register_buffer('dependent_case',matrix);self.reference=matrix.clone()

    def verify(self):
        if hashlib.sha256(self.path.read_bytes()).hexdigest()!=self.digest or json.dumps(self.rules,sort_keys=True)!=self.rule_state:raise RuntimeError('Quantity definitions changed')
        if self.cases!=tuple(self.rules['cases']):raise RuntimeError('Quantity case index changed')
        if not torch.equal(self.dependent_case,self.reference.to(self.dependent_case.device)):raise RuntimeError('Quantity case matrix changed')
        return True

    @staticmethod
    def variant(rows):
        ordinary=[r for r in rows if not r.get('labels')]
        forms=sorted({r['form'] for r in (ordinary or rows)},key=lambda f:(-len(f),f))
        return forms[0] if forms else None

    def phrase(self,lexicon,spec,case,number=None,lexeme=None):
        self.verify();quantity=spec['quantity'];noun=spec['lemma'];adjectives=spec.get('adjectives',[])
        if isinstance(quantity,bool) or not isinstance(quantity,int):raise ValueError('Integer quantity required')
        if 'collective' in spec and not isinstance(spec['collective'],bool):raise ValueError('Collective selection must be boolean')
        if quantity<=1 and spec.get('collective'):return dict(status='needs_clarification',field='object.collective',reason='collective_not_applicable_to_quantity')
        if quantity<0:return dict(status='needs_clarification',field='object.quantity',reason='negative_count')
        if str(quantity) not in self.rules['lemmas']:return dict(status='needs_grammar_rule',field='object.quantity',reason='quantity_outside_current_stage',quantity=quantity)
        if not isinstance(noun,str) or not noun:raise ValueError('Noun lemma required')
        analyses=[r for r in lexicon.analyse(noun) if r['features']['pos']=='subst' and (lexeme is None or r['lexeme']==lexeme)]
        exact=[r for r in analyses if r['form']==noun];analyses=exact or analyses
        signatures=sorted({(r['lemma'],r['lexeme'],r['features']['gender'],r['features'].get('collectivity','ncol')) for r in analyses})
        if not signatures:return dict(status='needs_inflection_data',field='object',reason='unknown_noun',value=noun)
        outcomes=[];evidence=[];missing=[];agreement_numbers=set();agreement_genders=set()
        for lemma,lexeme_id,gender,collectivity in signatures:
            noun_number='pl'
            if quantity==1:
                noun_number='sg' if lexicon.lookup(lemma,lexeme=lexeme_id,pos='subst',number='sg',case='nom') else 'pl'
            if number is not None and number!=noun_number:
                return dict(status='needs_clarification',field='object.number',reason='number_conflicts_with_quantity',expected_number=noun_number)
            if quantity==1:
                numerals=lexicon.lookup('jeden',pos='adj',number=noun_number,case=case,gender=gender,degree='pos')
            else:
                collective=quantity>1 and collectivity=='col'
                if collectivity=='pt' and 'collective' not in spec:
                    return dict(status='needs_clarification',field='object.collective',reason='plural_only_counting_kind_required')
                collective=spec.get('collective',collective)
                if not isinstance(collective,bool):raise ValueError('Collective selection must be boolean')
                if quantity>1 and collectivity=='col' and not collective:
                    return dict(status='needs_clarification',field='object.collective',reason='collective_required_by_noun')
                numerals=lexicon.lookup(self.rules['lemmas'][str(quantity)],pos='num',number='pl',case=case,gender=gender,collectivity='col' if collective else 'ncol')
                if case in ('dat','loc') and any(r['features']['accommodation']=='congr' for r in numerals):
                    numerals=[r for r in numerals if r['features']['accommodation']=='congr']
                if case in ('nom','acc') and any(r['features']['accommodation']=='rec' for r in numerals):
                    numerals=[r for r in numerals if r['features']['accommodation']=='rec']
            if not numerals:missing.append(dict(lemma=lemma,field='numeral',gender=gender));continue
            accommodations={r['features'].get('accommodation','congr') for r in numerals}
            for accommodation in accommodations:
                if accommodation not in ('congr','rec'):continue
                num_rows=[r for r in numerals if r['features'].get('accommodation','congr')==accommodation]
                row=self.dependent_case[int(accommodation=='rec'),self.cases.index(case)]
                noun_case=self.cases[int(row.argmax())]
                noun_rows=lexicon.lookup(lemma,lexeme=lexeme_id,pos='subst',number=noun_number,case=noun_case,gender=gender)
                surface=self.variant(noun_rows)
                if not surface:missing.append(dict(lemma=lemma,field='noun'));continue
                # Alternative inflected spellings remain recorded; modifier
                # agreement uses the selected noun's grammatical features.
                chosen=[r for r in noun_rows if r['form']==surface]
                modifiers=adjective_phrase(lexicon,surface,chosen,adjectives)
                if modifiers['status']!='prepared':missing.append(modifiers);continue
                outcomes.append(self.variant(num_rows)+' '+modifiers['form'])
                agreement_numbers.add('sg' if accommodation=='rec' else noun_number)
                agreement_genders.add('n' if accommodation=='rec' else gender)
                evidence.extend(num_rows+noun_rows+modifiers['evidence'])
        distinct=sorted(set(outcomes))
        if missing:return dict(status='needs_inflection_data',field='object',reason='quantity_phrase_forms_missing',details=missing)
        if len(distinct)!=1:return dict(status='needs_clarification',field='object',reason='quantity_phrase_ambiguous',candidates=distinct)
        return dict(status='prepared',form=distinct[0],evidence=evidence,quantity=quantity,
            agreement_number=next(iter(agreement_numbers)) if len(agreement_numbers)==1 else None,
            agreement_gender=next(iter(agreement_genders)) if len(agreement_genders)==1 else None)
