"""Input-only semantic features from complete local dictionary glosses.

All available senses contribute; no intent labels, answer bank or generated
response is read here. Hashing compresses the concept bag, not the source text.
"""
import hashlib,math,re
from collections import Counter
from functools import lru_cache
from tsi_rebuild_20261028.inflections import InflectionLexicon

HASH_DIMENSIONS=128
DIMENSIONS=HASH_DIMENSIONS+4
STOP=frozenset('być ten ta to taki który jaki się oraz lub albo od do dla przez przy pod nad we ze na po jako też bardzo mieć'.split())
CONTENT={'subst','depr','fin','inf','praet','adj','adv','ger'}

class DictionarySemantics:
    def __init__(self,lexicon):self.lexicon=lexicon;self.morphology=InflectionLexicon()
    @lru_cache(maxsize=16384)
    def concepts(self,word):
        rows=self.morphology.analyse(word)
        if rows:
            values={r['lemma'].casefold() for r in rows if r['features'].get('pos') in CONTENT}
        else:values={word.casefold()}
        return tuple(sorted(values-STOP))
    @lru_cache(maxsize=8192)
    def record(self,word):
        entries=self.lexicon.lookup(word)
        senses=[];ids=[]
        for entry in entries:
            ids.append(entry['entry_id'])
            for sense in entry['senses']:
                glosses=[g for g in sense.get('glosses',[]) if isinstance(g,str) and g.strip()]
                if glosses:senses.append(glosses)
        vector=[0.]*DIMENSIONS;tokens_read=0;negations_read=0
        for glosses in senses:
            counts=Counter()
            for gloss in glosses:
                words=re.findall(r'[^\W\d_]+',gloss.casefold())
                tokens_read+=len(words)
                previous=()
                for token in words:
                    if token in ('nie','bez','brak'):
                        current=('NEG:'+token,);negations_read+=1
                    else:current=self.concepts(token)
                    for concept in current:counts['word:'+concept]+=1
                    for left in previous:
                        for right in current:counts['pair:'+left+'>'+right]+=.5
                    if current:previous=current
            part=[0.]*HASH_DIMENSIONS
            for concept,count in counts.items():
                code=hashlib.blake2b(concept.encode('utf-8'),digest_size=8,person=b'TSI-meaning').digest()
                position=int.from_bytes(code[:4],'little')%HASH_DIMENSIONS
                part[position]+=(1. if code[4]&1 else -1.)*math.log1p(count)
            norm=math.sqrt(sum(v*v for v in part)) or 1.
            for i,value in enumerate(part):vector[i]+=value/norm/max(1,len(senses))
        # Metadata is distinct from a truth verdict. In particular, a negation
        # in one dictionary sense does not negate all senses of the word.
        vector[128]=float(bool(senses))
        vector[129]=len(senses)/(1+len(senses))
        vector[130]=float(negations_read>0)
        vector[131]=negations_read/max(1,tokens_read)
        # The remaining magnitude retains ambiguity dilution. No sense is
        # selected behind the user's back and no definition is silently cut.
        return dict(vector=tuple(vector),entry_ids=tuple(ids),senses=len(senses),
                    gloss_tokens_read=tokens_read,source='local_dictionary_full_glosses',
                    unknown=not bool(senses),definitions_truncated=False)
    def matrix(self,source):
        import torch
        result=torch.zeros((*source.shape,DIMENSIONS),device=source.device,dtype=torch.float32)
        for i,row in enumerate(source.detach().cpu().tolist()):
            text=bytes(v-4 for v in row if v>=4).decode('utf-8')
            for match in re.finditer(r'[^\W\d_]+',text):
                # U:/A:/BRAK| are protocol metadata, not vocabulary evidence.
                if match[0] in ('U','A','BRAK'):continue
                record=self.record(match[0].casefold())
                start=1+len(text[:match.start()].encode('utf-8'))
                end=1+len(text[:match.end()].encode('utf-8'))
                result[i,start:end]=torch.tensor(record['vector'],device=source.device)
        return result
