"""Word/form anchors from the complete local dictionary, never answer labels."""
import re
from functools import lru_cache
import torch
from tsi_rebuild_20261028.dictionary_read import dictionary

class LexicalFeatures:
 width=13
 def __init__(self,width=9):self.width=width;self.lexicon=dictionary()
 @lru_cache(maxsize=4096)
 def info(self,word):
  entries=self.lexicon.lookup(word)
  lemmas=frozenset(r['lemma'].casefold() for r in entries)
  content=any(r.get('pos') in ('noun','verb','adjective','adverb','numeral','proper_noun','adj','adv') for r in entries)
  return lemmas,bool(entries),content
 def matrix(self,source):
  result=torch.zeros((*source.shape,self.width),device=source.device,dtype=torch.float32)
  for i,row in enumerate(source.detach().cpu().tolist()):
   text=bytes(v-4 for v in row if v>=4).decode('utf-8');cut=text.rindex('\n')
   segments=(text[5:cut],text[cut+1:]);offsets=(5,cut+1);tokens=[]
   for segment,value in enumerate(segments):
    group=[]
    for match in re.finditer(r'[^\W\d_]+|\d+(?::\d+)?',value):
     word=match[0].casefold();number=word[0].isdigit()
     lemmas,known,content=(frozenset(),False,False) if number else self.info(word)
     begin=offsets[segment]+match.start();end=offsets[segment]+match.end()
     group.append(dict(word=word,lemmas=lemmas,known=known,content=content,number=number,
          start=len(text[:begin].encode())+1,end=len(text[:end].encode())+1))
    tokens.append(group)
   for segment,group in enumerate(tokens):
    other=tokens[1-segment];surfaces={t['word'] for t in other};lemmas=set().union(*(t['lemmas'] for t in other))
    for token in group:
     vector=[float(segment==0),float(segment==1),float(token['word'] in surfaces),
       float(bool(token['lemmas']&lemmas)),float(token['known']),float(token['number']),0.,0.,float(token['content'])]
     result[i,token['start']:token['end'],:9]=torch.tensor(vector,device=source.device)
     result[i,token['start'],6]=1.;result[i,token['end']-1,7]=1.
   # Propagate lexical evidence from a field label to its value. This is a
   # relation in the input, never a choice of the requested answer.
   fields=list(re.finditer(r'(?:^|[.;]\s+|\n)\s*([^\W\d_][^:.\n]*):\s*',segments[0])) if self.width>=13 else []
   for field_index,field in enumerate(fields):
    label=field.group(1)
    value_end=fields[field_index+1].start() if field_index+1<len(fields) else len(segments[0])
    value=segments[0][field.end():value_end].rstrip(' .;')
    if not value:continue
    exact=False;lemma=False
    for word in re.findall(r'[^\W\d_]+',label.casefold()):
     forms,_,_=self.info(word)
     exact |= any(word==t['word'] for t in tokens[1])
     lemma |= any(bool(forms&t['lemmas']) for t in tokens[1])
    begin=5+field.end();end=begin+len(value)
    begin=len(text[:begin].encode())+1;end=len(text[:end].encode())+1
    result[i,begin:end,9]=float(exact);result[i,begin:end,10]=float(lemma)
    result[i,begin,11]=1.;result[i,end-1,12]=1.
  return result

 def dialogue_matrix(self,source):
  # Reuse the same dictionary and relation features with byte-exact mapping.
  # The final A: marker is metadata, not the question or an answer candidate.
  from tsi_rebuild_20261028.core import encode
  result=torch.zeros((*source.shape,self.width),device=source.device)
  for i,row in enumerate(source.detach().cpu().tolist()):
   text=bytes(v-4 for v in row if v>=4).decode('utf-8')
   end=text.rfind('\nA:') if text.endswith('\nA:') else len(text)
   start=text.rfind('\n',0,end)+1
   if text[start:start+3]=='U: ':start+=3
   context=text[:start];question=text[start:end]
   clean=re.sub(r'(?m)^[UA]:',lambda m:' '*len(m[0]),context)
   virtual='BRAK|'+clean+'\n'+question
   packed=torch.tensor([[1]+encode(virtual)+[3]],device=source.device)
   features=self.matrix(packed)[0]
   count=len(context.encode());length=len(question.encode())
   result[i,1:1+count]=features[6:6+count]
   result[i,1+count:1+count+length]=features[7+count:7+count+length]
  return result

 def semantic_matrix(self,source):
  if not hasattr(self,'semantic_dictionary'):
   from dictionary_semantics_20261102 import DictionarySemantics
   self.semantic_dictionary=DictionarySemantics(self.lexicon)
  return self.semantic_dictionary.matrix(source)
