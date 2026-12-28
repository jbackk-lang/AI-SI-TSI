"""Larger offline language curriculum, with social dialogue and retained attribution."""
import json,random,re
from pathlib import Path
from social_dialogue_curriculum_20261026 import build_social
from unified_conversation import fresh_state,update_state
from adaptive_conversation_context import build_prompt

def build_language(tok,reader,role_tokens=False,max_tokens=300):
 w=Path(__file__).resolve().parent;root=w/'language-extension-20261026-v1';raw=json.loads((root/'data.json').read_text(encoding='utf-8'));audit=json.loads((root/'quality-audit.json').read_text(encoding='utf-8'));reject={r['word'] for r in audit['metadata_candidates_to_review']}
 out=build_social(tok,reader,role_tokens,max_tokens);counts={};removed=[]
 for split,episodes in raw.items():
  added=[]
  for episode in episodes:
   if episode['word'] in reject:removed.append((split,episode['word'],'grammatical_metadata'));continue
   # Use this corpus to teach language, not unsupported historical, medical or
   # numerical claims in usage examples. Exclude the entire such episode.
   example=episode['turns'][1]['answer'];definition=episode['turns'][0]['answer']
   if re.search(r'\d',example) or re.search(r'\b(?:chorob|pacjent|lecz|objaw|leków|leczen)',example,re.I) or len(re.findall(r'\b[A-ZĄĆĘŁŃÓŚŹŻ][a-ząćęłńóśźż]+',example))>1:
    removed.append((split,episode['word'],'usage_example_requires_separate_factual_review'));continue
   state=fresh_state()
   for turn,item in enumerate(episode['turns']):
    user,answer=item['user'],item['answer'];decision=reader.read(user);state=update_state(state,user,decision);goal=decision['goal'] if decision.get('accepted') else 'other'
    try:
     prompt,budget=build_prompt(state,user,goal,tok,max_tokens=max_tokens,role_tokens=role_tokens);current={**state,'turns':[]};query,_=build_prompt(current,user,goal,tok,max_tokens=max_tokens)
     if budget['omitted_whole_turns'] or len(tok.encode(query).ids)+len(tok.encode(answer).ids)+4>384:raise ValueError('Whole example too long')
    except ValueError:removed.append((split,episode['word'],'context_overflow'));continue
    added.append(dict(prompt=prompt,decoder_prompt=query,answer=answer,user=user,history=list(state['turns']),episode=episode['id'],topic='dictionary_definition' if turn==0 else 'dictionary_usage',turn=turn+1,split=split,evidence_scope=False,source=episode['source'],context_budget=budget));state['turns'].append(dict(user=user,assistant=answer))
  out[split]+=added;counts[split]=len(added)
  # Fixed balanced samples for frequent checks; full controls remain preserved
  # in the source corpus and are not promoted into the training split.
  if split in ('dev','held'):
   groups={topic:[r for r in out[split] if r['topic']==topic] for topic in sorted({r['topic'] for r in out[split]})};rng=random.Random(261032 if split=='dev' else 261033);selected=[]
   for topic,rows in groups.items():rng.shuffle(rows);selected+=rows[:24 if split=='dev' else 16]
   out[split]=selected
 keys=[{(r['prompt'],r['decoder_prompt']) for r in out[s]} for s in ('train','dev','held')];assert not(keys[0]&keys[1] or keys[0]&keys[2] or keys[1]&keys[2])
 out['audit']={'offline_corpus_added':counts,'episodes_excluded':removed,'source_manifest':json.loads((root/'manifest.json').read_text(encoding='utf-8')),'runtime_answer_rules_added':False,'corpus_sentence_truth_not_used_as_user_facts':True,'final_rows':{s:len(out[s]) for s in ('train','dev','held')}}
 return out
