"""Experimental discrete semantic memory. Explicit lexical data, not a trained language model.
Form/sense incidence and sense/features are separate matrices. No active reader is replaced.
"""
from pathlib import Path
import re,json
import numpy as np
from meaning_lexicon import read
from physical_units import plain

FEATURES=('geometry','mathematics','physics','chemistry','agriculture','part','quantity','shape','operator','negation','include','exclude','revision')
ADDITIONS={
 'root_math':('Rozwiązanie równania albo pierwiastek liczby; znaczenie matematyczne.',['pierwiastek','pierwiastka','pierwiastkiem','pierwiastki'],['mathematics','quantity']),
 'element_chemistry':('Pierwiastek chemiczny; nie pierwiastek liczby.',['pierwiastek','pierwiastka','pierwiastkiem','pierwiastki'],['chemistry']),
 'field_physics':('Pole fizyczne; nie pole powierzchni figury.',['pole','pola','polu','polem'],['physics']),
 'field_agriculture':('Pole jako teren rolny.',['pole','pola','polu','polem'],['agriculture']),
 'context_physics':('Wskazówka dziedziny fizyki.',['elektryczne','elektrycznego','elektrycznym','magnetyczne','magnetycznego','magnetycznym','natężenie','natężenia'],['physics']),
 'context_agriculture':('Wskazówka dziedziny rolnictwa.',['rolne','rolnego','rolnym','pszenica','pszenicą','pszenicy','zboże','zboża','obsiano'],['agriculture']),
 'context_chemistry':('Wskazówka dziedziny chemii.',['chemiczny','chemicznego','chemicznym','atomy','atomów','atomowa','atomową','atomowej','atomowy','atomowego','tlen','węgiel'],['chemistry']),
 'context_mathematics':('Wskazówka dziedziny matematyki.',['równanie','równania','równaniu','liczba','liczby','liczbą','kwadratowy','kwadratowego'],['mathematics'])}
EXTRA_FORMS={'top':['dekiel','dekla','deklem','dekielka','nakrywka','nakrywki','nakrywkę','nakrywką'],
 'include':['dodaj','dodawaj','uwzględnij','uwzględniaj','z','ze'],
 'exclude':['bez','pomiń','pomijaj','usuń','usuwaj'], 'negation':['nie']}
STOP=set(plain('oblicz wyznacz jakie jaki jaka jest sa to ten ta tego tej ma ile wynosi i oraz albo lub a prosze tez takze z 9 nowe nowego rodzaju pokaz dalej liczbe nieznane granice').split())-{'z'}

def pack_ternary(matrix):
    flat=np.asarray(matrix).ravel()
    if not np.isin(flat,[-1,0,1]).all():raise ValueError('Macierz musi być trójwartościowa.')
    codes=np.where(flat==-1,2,flat).astype(np.uint8);codes=np.pad(codes,(0,(-len(codes))%4))
    return np.sum(codes.reshape(-1,4)<<np.array([0,2,4,6],dtype=np.uint8),axis=1,dtype=np.uint8)
def unpack_ternary(packed,shape):
    codes=((packed[:,None]>>np.array([0,2,4,6],dtype=np.uint8))&3).ravel()[:int(np.prod(shape))]
    if np.any(codes==3):raise ValueError('Niedozwolony kod wartości.')
    return np.where(codes==2,-1,codes.astype(np.int8)).astype(np.int8).reshape(shape)

class LexicalMatrixMemory:
 def __init__(self):
    entries=read()['concepts'];self.entries={k:dict(v,forms=list(v['forms'])) for k,v in entries.items()}
    for k,(meaning,forms,features) in ADDITIONS.items():self.entries[k]={'meaning':meaning,'forms':forms,'features':features}
    for k,forms in EXTRA_FORMS.items():self.entries[k]['forms']+=forms
    self.ids=sorted(self.entries);self.index={k:i for i,k in enumerate(self.ids)}
    form_senses={}
    for key,entry in self.entries.items():
     for form in entry['forms']:form_senses.setdefault(plain(form),set()).add(key)
    self.forms=sorted(form_senses);self.form_index={s:i for i,s in enumerate(self.forms)}
    self.W=np.zeros((len(self.forms),len(self.ids)),dtype=np.uint8)
    self.C=np.zeros((len(self.ids),len(FEATURES)),dtype=np.int8)
    for form,senses in form_senses.items():
     for sense in senses:self.W[self.form_index[form],self.index[sense]]=1
    for key,entry in self.entries.items():
     features=entry.get('features')
     if features is None:
      features=['geometry']
      if key in ('top','bottom'):features+=['part']
      if key in ('area','volume','capacity','length','width','height','perimeter','distance','radius','diameter'):features+=['quantity','mathematics']
      if key in ('triangle','square','rectangle','rhombus','box','cube','disk','circle','polygon','quadrilateral'):features+=['shape']
      if key in ('include','exclude','negation','revision'):features=['operator',key]
     for feature in features:self.C[self.index[key],FEATURES.index(feature)]=1
    # Opposite inclusion operators remain different even after quantization.
    self.C[self.index['exclude'],FEATURES.index('include')]=-1
    self.C[self.index['include'],FEATURES.index('exclude')]=-1
    self.packed_W=np.packbits(self.W,axis=1);self.packed_C=pack_ternary(self.C)
    assert np.array_equal(self.W,np.unpackbits(self.packed_W,axis=1)[:,:len(self.ids)])
    assert np.array_equal(self.C,unpack_ternary(self.packed_C,self.C.shape))

 def lookup(self,form):
    i=self.form_index.get(plain(form))
    return [] if i is None else [self.ids[j] for j in np.flatnonzero(self.W[i])]

 def inspect(self,text,quantized=True):
    if not isinstance(text,str) or not 1<=len(text)<=1000:raise ValueError('Podaj od 1 do 1000 znaków.')
    C=unpack_ternary(self.packed_C,self.C.shape) if quantized else self.C
    W=np.unpackbits(self.packed_W,axis=1)[:,:len(self.ids)] if quantized else self.W
    tokens=list(re.finditer(r'[^\W\d_]+|\d+(?:[.,]\d+)?|[^\w\s]',text,re.UNICODE));mentions=[];unknown=[];cursor=0
    while cursor<len(tokens):
     match=None
     for end in range(min(cursor+5,len(tokens)),cursor,-1):
      start_pos,end_pos=tokens[cursor].start(),tokens[end-1].end();phrase=plain(text[start_pos:end_pos]);row=self.form_index.get(phrase)
      if row is not None:
       match={'text':text[start_pos:end_pos],'start':start_pos,'end':end_pos,'candidates':[self.ids[j] for j in np.flatnonzero(W[row])],'token_index':cursor,'token_end':end};break
     if match:mentions.append(match);cursor=end
     else:
      token=tokens[cursor];word=plain(token.group())
      if word.isalpha() and word not in STOP:unknown.append({'text':token.group(),'start':token.start(),'end':token.end()})
      cursor+=1
    for m in mentions:
     if len(m['candidates'])==1:m['sense']=m['candidates'][0];m['method']='explicit_form'
     else:
      # Context is restricted to the same punctuation-delimited clause.
      left=max((x.end() for x in re.finditer(r'[.;?!]',text[:m['start']])),default=0)
      after=re.search(r'[.;?!]',text[m['end']:]);right=m['end']+after.start() if after else len(text)
      # Bind context to this mention, stopping before the next ambiguous noun.
      following=[n['start'] for n in mentions if n['start']>=m['end'] and len(n['candidates'])>1]
      if following:right=min(right,min(following))
      context=np.zeros(5,dtype=np.int16)
      right_context=[n for n in mentions if m['end']<=n['start']<right and len(n['candidates'])==1]
      for n in right_context:context+=C[self.index[n['candidates'][0]],:5].astype(np.int16)
      if not np.any(context):
       # Preposed adjectives are supported within two tokens, not across a prior sentence.
       previous=[n for n in mentions if left<=n['start']<m['start'] and len(n['candidates'])==1 and n['token_end']>=m['token_index']-2]
       for n in previous:
        if not re.search(r'\b(?:i|oraz|ani|a|ale|lub|albo)\b',plain(text[n['end']:m['start']])):context+=C[self.index[n['candidates'][0]],:5].astype(np.int16)
      scores={k:int(C[self.index[k],:5].astype(np.int16)@context) for k in m['candidates']}
      winners=[k for k,v in scores.items() if v>0]
      # Conflicting domains do not become certain merely through repeated keywords.
      m['sense']=winners[0] if len(winners)==1 else None;m['method']='context_features' if m['sense'] else 'ambiguous';m['context_scores']=scores
    for m in mentions:
     m['feature_vector']=C[self.index[m['sense']]].astype(int).tolist() if m['sense'] else None
    events=[];issues=[]
    for m in mentions:
     if m['sense'] not in ('top','bottom'):continue
     prefix=[]
     for token in reversed(tokens[:m['token_index']]):
      word=plain(token.group())
      if re.fullmatch(r'[.;?!,]',word):break
      senses=self.lookup(word)
      if any(s in ('top','bottom','box','cube') for s in senses):break
      if len(prefix)>=5:break
      prefix.insert(0,word)
     operator=None;negations=0
     for word in reversed(prefix):
      senses=self.lookup(word)
      if operator is None:
       if 'include' in senses:operator=1
       elif 'exclude' in senses:operator=-1
      elif 'negation' in senses:negations+=1
     # A postposed command is local to this noun; never steal a verb from a following noun.
     post=[];next_noun=False
     for token in tokens[m['token_end']:]:
      word=plain(token.group())
      if re.fullmatch(r'[.;?!,]',word) or word in ('i','oraz','ani','a','ale','lub','albo'):break
      senses=self.lookup(word)
      if any(s in ('top','bottom','box','cube') for s in senses):next_noun=True;break
      if len(post)>=4:break
      post.append(word)
     source='prefix'
     if not next_noun and post:
      signs=[];post_neg=0;post_unknown=False
      for word in post:
       senses=self.lookup(word)
       if 'negation' in senses:post_neg+=1
       elif 'include' in senses:signs.append(1)
       elif 'exclude' in senses:signs.append(-1)
       elif word not in STOP:post_unknown=True
      if len(signs)==1 and not post_unknown:
       if operator is None:operator=signs[0];negations=post_neg;source='postposed'
       elif operator*(-1 if negations else 1)!=signs[0]*(-1 if post_neg else 1):
        issues.append({'kind':'operator_conflict','start':m['start'],'message':'Przeciwne operatory przy tej samej części.'});operator=None
     if negations>1:issues.append({'kind':'negation_scope','start':m['start'],'message':'Wielokrotna negacja wymaga doprecyzowania.'});value=None
     else:value=bool(operator*(-1 if negations else 1)>0) if operator is not None else None
     inherited=False
     if operator is None and events:
      gap=plain(text[events[-1]['end']:m['start']])
      if re.fullmatch(r'\s*,?\s*(?:i|oraz|ani)\s*',gap):value=events[-1]['included'];inherited=True
     revised=any('revision' in self.lookup(word) for word in prefix)
     events.append({'operator_source':source,'revised':revised,'inherited_scope':inherited,'target':m['sense'],'included':value,'text':m['text'],'start':m['start'],'end':m['end'],'operator_sign':operator,'operator_matrix':[[operator]] if operator is not None else None,'negation_matrix':[[-1 if negations else 1]],'negations':negations})
    for previous,current in zip(events,events[1:]):
     gap=plain(text[previous['end']:current['start']])
     if re.search(r'\b(?:lub|albo)\b',gap) and not re.search(r'[.;?!]',gap):
      previous['included']=None;current['included']=None
      issues.append({'kind':'alternative_scope','message':'Alternatywa wymaga rozstrzygnięcia zakresu warunków.'})
    constraints={}
    for event in events:
     key,value=event['target'],event['included']
     if key in constraints and constraints[key]!=value and not event['revised']:
      constraints[key]=None;issues.append({'kind':'conflict','target':key,'message':'Sprzeczne warunki bez jawnej poprawki.'})
     else:constraints[key]=value
    ambiguous=[m for m in mentions if m['sense'] is None]
    return {'schema':'tsi.lexical_matrix/1','feature_schema':list(FEATURES),'input':text,'mentions':mentions,'events':events,'constraints':constraints,'unknown_words':unknown,'issues':issues,
      'needs_clarification':bool(ambiguous or unknown or issues or any(v is None for v in constraints.values())),'quantized':quantized,'scope':'Jawna pamięć znaczeń i kontrolowany kontekst; nie pełna interpretacja zadania ani wyuczony model języka.'}

 def stats(self):
    dense=(self.W.size+self.C.size)*4;packed=self.packed_W.nbytes+self.packed_C.nbytes
    return {'concepts':len(self.ids),'forms':len(self.forms),'features':len(FEATURES),'word_sense_shape':list(self.W.shape),'sense_feature_shape':list(self.C.shape),'float32_matrix_bytes':dense,'uint8_int8_matrix_bytes':self.W.nbytes+self.C.nbytes,'prototype_resident_matrix_bytes':self.W.nbytes+self.C.nbytes+packed,'packed_matrix_bytes':packed,'matrix_size_reduction':dense/packed,'scope':'Rozmiary samych macierzy, bez indeksu słów, definicji, kodu i środowiska Python. Prototyp przechowuje także macierze referencyjne; packed_matrix_bytes nie oznacza całego zużycia RAM. Kwantyzacja jest bezstratna dla jawnych wartości 0/1 i -1/0/1.'}

if __name__=='__main__':
 import argparse
 parser=argparse.ArgumentParser();parser.add_argument('text',nargs='?');args=parser.parse_args();memory=LexicalMatrixMemory();print(json.dumps(memory.inspect(args.text) if args.text else memory.stats(),ensure_ascii=False,indent=2))

