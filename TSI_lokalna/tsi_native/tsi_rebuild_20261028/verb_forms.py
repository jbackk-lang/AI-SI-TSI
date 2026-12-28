"""Composition of finite verb forms from local paradigms and protected rules."""
import hashlib
import json
from pathlib import Path
import torch
from torch import nn


class VerbIssue(Exception):
    def __init__(self,status,reason,**details):self.result=dict(status=status,field='predicate',reason=reason,**details)


class VerbForms(nn.Module):
    def __init__(self):
        super().__init__();self.path=Path(__file__).parent/'data/grammar/verbs.json'
        raw=self.path.read_bytes();self.digest=hashlib.sha256(raw).hexdigest();self.rules=json.loads(raw);self.rule_state=json.dumps(self.rules,sort_keys=True)
        self.register_buffer('tense_aspect',torch.tensor([[1,0],[1,1],[1,1]],dtype=torch.bool));self.reference=self.tense_aspect.clone()
    def verify(self):
        if hashlib.sha256(self.path.read_bytes()).hexdigest()!=self.digest or json.dumps(self.rules,sort_keys=True)!=self.rule_state:raise RuntimeError('Verb construction rules changed')
        if not torch.equal(self.tense_aspect,self.reference.to(self.tense_aspect.device)):raise RuntimeError('Tense/aspect matrix changed')
        return True
    def problem(self,status,reason,**details):raise VerbIssue(status,reason,**details)
    def surface(self,rows):
        if not rows:self.problem('needs_inflection_data','no_matching_verb_form')
        ordinary=[r for r in rows if not r.get('labels')];rows=ordinary or rows
        forms={r['form'] for r in rows};lexemes={r['lexeme'] for r in rows}
        if len(forms)>1 and len(lexemes)>1:self.problem('needs_clarification','verb_lexeme_ambiguous',candidates=sorted(forms))
        return sorted(forms,key=lambda s:(-len(s),s))[0]

    def prepare(self,lexicon,lemma,number,person,genders,*,tense='present',mood='indicative',aspect=None,lexeme=None):
        self.verify()
        try:
            if tense not in self.rules['tenses']:self.problem('needs_grammar_rule','tense_not_enabled',tense=tense)
            if mood not in self.rules['moods']:self.problem('needs_grammar_rule','mood_not_enabled',mood=mood)
            if aspect not in (None,'imperf','perf'):raise ValueError('Invalid aspect')
            if mood=='conditional' and tense!='present':self.problem('needs_clarification','conditional_has_no_tense_parameter')
            extra={'aspect':aspect} if aspect else {}
            infinitives=lexicon.lookup(lemma,lexeme=lexeme,pos='inf',**extra)
            if not infinitives:self.problem('needs_inflection_data','infinitive_missing',lemma=lemma)
            aspects={r['features']['aspect'] for r in infinitives};rows=[];choices=[]
            if mood=='indicative' and tense=='present':
                if not any(self.tense_aspect[0,self.rules['aspects'].index(a)] for a in aspects):self.problem('needs_clarification','perfective_has_no_present',expected_tense='future')
                rows=lexicon.lookup(lemma,lexeme=lexeme,pos='fin',number=number,person=person,tense='present',**extra)
                choices.append(self.surface(rows))
            elif mood=='indicative' and tense=='future':
                for a in sorted(aspects):
                    if a=='perf':
                        part=lexicon.lookup(lemma,lexeme=lexeme,pos='fin',number=number,person=person,tense='future',aspect=a)
                        choices.append(self.surface(part));rows.extend(part)
                    else:
                        auxiliary=lexicon.lookup(self.rules['auxiliary'],pos='bedzie',number=number,person=person)
                        aux=self.surface(auxiliary);rows.extend(auxiliary)
                        if lemma==self.rules['auxiliary']:choices.append(aux)
                        else:
                            inf=[r for r in infinitives if r['features']['aspect']==a]
                            choices.append(aux+' '+self.surface(inf));rows.extend(inf)
            else:
                # Past and conditional need grammatical gender, not a guess
                # based on a person's name or the first candidate returned.
                for gender in sorted(genders):
                    past=lexicon.lookup(lemma,lexeme=lexeme,pos='praet',number=number,gender=gender,**extra)
                    required='nagl' if person==3 or mood=='conditional' else 'agl'
                    past=[r for r in past if r['features'].get('agglutination',required)==required]
                    stem=self.surface(past);rows.extend(past)
                    if mood=='conditional':stem+=self.rules['conditional_particle']
                    if person!=3:
                        vocalic='nwok' if stem[-1].lower() in self.rules['vowels'] else 'wok'
                        suffix=lexicon.lookup(self.rules['auxiliary'],pos='aglt',number=number,person=person,vocalic=vocalic)
                        stem+=self.surface(suffix);rows.extend(suffix)
                    choices.append(stem)
            variants=sorted(set(choices))
            if len(variants)!=1:self.problem('needs_clarification','gender_or_aspect_required',candidates=variants)
            return dict(status='prepared',form=variants[0],evidence=rows,mood=mood,tense=tense if mood=='indicative' else None)
        except VerbIssue as error:return error.result
