"""Select whole user evidence and dialogue turns by the real token budget.

This module never deletes stored history, rewrites source text, or creates facts
from an assistant answer. Lexical relevance is only a capacity tie-breaker.
"""
import re,unicodedata

def terms(text):
 plain=''.join(c for c in unicodedata.normalize('NFKD',str(text).lower().replace('ł','l')) if not unicodedata.combining(c))
 return {w for w in re.findall(r'\w+',plain) if len(w)>2 and w not in {'jaki','jaka','jakie','jakiego','jest','czy','podaj','what','the','and','który','ktory'}}

def build_prompt(state,text,goal,tokenizer=None,max_tokens=220,role_tokens=False):
 if not isinstance(max_tokens,int) or isinstance(max_tokens,bool) or max_tokens<1:raise ValueError('Invalid context token budget')
 events=state.get('events',[]);facts='brak'
 if events and not state.get('uncertain'):
  facts='aktualna godzina='+str(events[-1]['value'])
  if len(events)>1:facts+='; poprzednia godzina='+str(events[-2]['value'])
 if state.get('uncertain'):facts='nierozstrzygnięta zmiana; poproś o doprecyzowanie godziny'
 # State keeps all entries. This list is only the view for this response.
 history=list(enumerate(state.get('turns',[])))
 evidence=[];seen=set()
 for index,row in enumerate(state.get('relational',[])):
  source=row.get('source')
  if not isinstance(source,str) or not source.strip() or source in seen:continue
  seen.add(source);evidence.append((index,source))
 available_turns=len(history);available_facts=len(evidence);query=terms(text)
 def rank(source):return len(query&terms(source))
 def render():
  lines=['Rozmowa TSI. Cel: '+goal+'.','Źródło [S1]: '+facts+'.']
  if evidence:lines.append('Źródło [S2]: '+' '.join(source for index,source in evidence))
  explicit=role_tokens and bool(history)
  for index,row in history:
   lines.extend((('[USER] ' if explicit else 'Użytkownik: ')+row['user'],('[ASSISTANT] ' if explicit else 'TSI: ')+row['assistant']))
  lines.append(('[USER] ' if explicit else 'Użytkownik: ')+text)
  return '\n'.join(lines)
 def size(prompt):return len(tokenizer.encode(prompt).ids) if tokenizer is not None else None
 prompt=render();count=size(prompt)
 while count is not None and count>max_tokens and history:
  # Preserve relevant earlier turns instead of retaining a fixed last-four slice.
  victim=min(range(len(history)),key=lambda i:(rank(history[i][1]['user']),history[i][0]))
  history.pop(victim);prompt=render();count=size(prompt)
 while count is not None and count>max_tokens and len(evidence)>1:
  victim=min(range(len(evidence)),key=lambda i:(rank(evidence[i][1]),evidence[i][0]))
  evidence.pop(victim);prompt=render();count=size(prompt)
 if count is not None and count>max_tokens:
  raise ValueError('Current question and its evidence exceed the context budget; select a shorter source or clarify the topic')
 return prompt,dict(retained_turns=len(history),omitted_whole_turns=available_turns-len(history),evidence_version=state.get('version',0),
   available_turns=available_turns,available_facts=available_facts,retained_facts=len(evidence),omitted_whole_facts=available_facts-len(evidence),
   context_tokens=count,context_token_limit=max_tokens,selection='whole_items_within_token_budget',storage_modified=False)
