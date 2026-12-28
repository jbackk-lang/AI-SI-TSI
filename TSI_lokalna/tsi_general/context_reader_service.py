"""Strict text adapter for the first trained transformer context task."""
from pathlib import Path
import hashlib,json,re
import torch
from timdr_transformer import MatrixContextReader,Config,role_matrix

class TransformerContextService:
    def __init__(self,root,meaning=None):
        self.root=Path(root);self.model=None;self.manifest=None;self.meaning=meaning

    def load(self):
        if self.model is not None:return
        meta=json.loads((self.root/'artifacts/context_transformer/active.json').read_text(encoding='utf-8'))
        path=self.root/meta['checkpoint']
        if hashlib.sha256(path.read_bytes()).hexdigest()!=meta['sha256']:raise ValueError('Context weights checksum mismatch')
        cp=torch.load(path,map_location='cpu',weights_only=True)
        if cp['format']!='role_matrix_v1':raise ValueError('Context schema mismatch')
        self.model=MatrixContextReader(Config(**cp['config']))
        self.model.load_state_dict(cp['weights']);self.model.eval();self.manifest=meta

    def encode(self,source,question):
        self.load()
        if self.meaning is None:
            from meaning_solver import MeaningSolver
            self.meaning=MeaningSolver()
        from english_context import question as en_question
        query=en_question(question)
        if query is None:
            q=re.fullmatch(r'\s*Czy\s+(\w+)\s+ma\s+(\w+)\s*\?\s*',question,re.I)
            if not q:return None
            parsed=self.frame(q[1]+' ma '+q[2]+'.')
            if parsed is None:return None
            query=dict(actor=parsed[0],object=parsed[1],language='pl',name=q[1],phrase=q[2])
        a,b=query['actor'],query['object']
        from compound_context import read_context
        analysis=read_context(source.strip(),self.frame)
        if analysis is None:return None
        facts=analysis['facts']
        tokens=['<cls>',a,'ma',b,'?','<sep>']
        for aa,bb,positive in facts:tokens.extend([aa]+([] if positive else ['nie'])+['ma',bb,'<sep>'])
        if len(tokens)>self.model.core.config.max_length:return None
        return tokens,facts,(a,b),analysis,query

    def frame(self,sentence):
        from english_context import frame as en_frame
        english=en_frame(sentence)
        if english is not None:return english
        # Explicit canonical SVO contract. Existing generic frame search can remain
        # ambiguous when masculine nominative and accusative have the same form.
        m=re.fullmatch(r'\s*(\w+)\s+(nie\s+)?ma\s+(\w+)\.\s*',sentence,re.I)
        if not m:return None
        morph=self.meaning.morphology
        actors={r['lemma'].casefold() for r in morph.lookup(m[1]) if r.get('pos')=='noun' and r.get('number')=='sg' and r.get('case')=='nom' and set(r.get('names',[]))&{'imię','nazwisko'}}
        required='gen' if m[2] else 'acc'
        objects={r['lemma'].casefold() for r in morph.lookup(m[3]) if r.get('pos')=='noun' and r.get('number')=='sg' and r.get('case')==required and not set(r.get('names',[]))&{'imię','nazwisko','nazwa_geograficzna'}}
        if len(actors)!=1 or len(objects)!=1:return None
        # Keep Unicode lemma spelling: no accent stripping or vocabulary whitelist.
        return next(iter(actors)),next(iter(objects)),not bool(m[2])

    @torch.inference_mode()
    def answer(self,source,question):
        direct=self.answer_actor(source,question)
        if direct is not None:return direct
        try:encoded=self.encode(source,question)
        except (OSError,ValueError,KeyError,RuntimeError):return None
        if encoded is None:return None
        tokens,facts,(a,b),analysis,query=encoded
        matrix=torch.tensor([role_matrix(facts,(a,b))]) if facts else torch.zeros(1,1,4)
        out=self.model(matrix,trace=True);probs=out['logits'].softmax(-1)[0];pred=int(probs.argmax())
        signs={positive for aa,bb,positive in facts if (aa,bb)==(a,b)}
        expected=0 if signs=={True} else 1 if signs=={False} else 2
        # An independent exact audit stops an unsupported neural prediction.
        status='confirmed' if pred==expected else 'audit_fallback'
        label=['T','F','U'][expected]
        queried=next((r for r in analysis['atoms'] if (r['actor'],r['object'])==(a,b)),None)
        conflict=bool(queried and any(queried['id'] in c['atoms'] and c['conflict'] for c in analysis['components']))
        wording={'T':'Tak — podany tekst to potwierdza.','F':'Nie — podany tekst temu zaprzecza.',
                 'U':'Tekst zawiera sprzeczne informacje o tej zależności.' if conflict else 'Podany tekst nie rozstrzyga tej informacji.'}[label]
        if query['language']=='en':
            from english_context import render
            wording=render(query,label,conflict)
        from english_context import lexical_details
        lexical=lexical_details(source,question)
        return dict(answer=wording,state=label,model_id=self.manifest['model_id'],neural_prediction=['T','F','U'][pred],
                    confidence=float(probs.max()),audit=status,trace=out['trace'],
                    language=query['language'],english_lexical_evidence=lexical,scope='bounded_possession_compound_context_pl_en',context_reading=analysis,evidence=[dict(actor=aa,object=bb,positive=p) for aa,bb,p in facts if (aa,bb)==(a,b)])

    def answer_actor(self,source,question):
        english=re.fullmatch(r'(?i)\s*Who\s+has\s+(?:(a|an)\s+)?([^\W\d_]+)\s*\?\s*',question)
        polish=re.fullmatch(r'(?i)\s*Kto\s+ma\s+([^\W\d_]+)\s*\?\s*',question)
        if not english and not polish:return None
        if self.meaning is None:
            from meaning_solver import MeaningSolver
            self.meaning=MeaningSolver()
        if english:
            from english_context import object_concept
            target=object_concept(english[1],english[2])
        else:
            options={r['lemma'].casefold() for r in self.meaning.morphology.lookup(polish[1]) if r.get('pos')=='noun' and r.get('case')=='acc' and not set(r.get('names',[]))&{'imię','nazwisko'}}
            target=next(iter(options)) if len(options)==1 else None
        if target is None:return None
        from compound_context import read_context
        analysis=read_context(source.strip(),self.frame)
        if analysis is None:return None
        related=[atom for atom in analysis['atoms'] if atom['object']==target]
        if any(any(atom['id'] in c['atoms'] and c['conflict'] for c in analysis['components']) for atom in related):
            return dict(state='U',answer='The text contains conflicting information.' if english else 'Tekst zawiera sprzeczne informacje.',answer_kind='entity_list',method='formal_possession_lookup',language='en' if english else 'pl',context_reading=analysis)
        names=[a['actor'] for a in related if a['state']=='T']
        surfaces={word.casefold():word for word in re.findall(r'[^\W\d_]+',source)}
        answer='; '.join(surfaces.get(name,name) for name in names)+'.' if names else ('The text does not establish who has it.' if english else 'Tekst nie rozstrzyga, kto to ma.')
        return dict(state='T' if names else 'U',answer=answer,answer_kind='entity_list',method='formal_possession_lookup',language='en' if english else 'pl',context_reading=analysis,scope='source_scoped_possession_roles')
