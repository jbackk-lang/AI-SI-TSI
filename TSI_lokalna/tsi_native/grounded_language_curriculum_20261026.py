"""All requested lexical facts are supplied; decoder must read encoder memory."""
import json,random
from pathlib import Path
from adaptive_conversation_context import build_prompt
from unified_conversation import fresh_state
from social_dialogue_curriculum_20261026 import build_social

def build_grounded(tok,reader,role_tokens=False,max_tokens=300):
 w=Path(__file__).resolve().parent;old=json.loads((w/'joint-dialogue-training-20261026-language-v4/data.json').read_text(encoding='utf-8'));raw=json.loads((w/'language-extension-20261026-v1/data.json').read_text(encoding='utf-8'));out=build_social(tok,reader,role_tokens,max_tokens);audit={};rng=random.Random(261034)
 for split in ('train','dev','held'):
  eligible={r['episode'] for r in old[split] if r['topic'].startswith('dictionary_')};episodes=[r for r in raw[split] if r['id'] in eligible];rng.shuffle(episodes);episodes=episodes[:128 if split=='train' else 20];added=[];skipped=[]
  def make(ep,definition,example,tag):
   state=fresh_state();state['relational']=[dict(source=definition+' Przykład użycia: '+example)]
   questions=[f'Co oznacza wyraz „{ep["word"]}” według podanego opisu?',f'Przytocz podany przykład użycia słowa „{ep["word"]}”.']
   for turn,(question,answer) in enumerate(zip(questions,(definition,example))):
    try:
     prompt,budget=build_prompt(state,question,'other',tok,max_tokens=max_tokens,role_tokens=role_tokens)
     query,_=build_prompt(fresh_state(),question,'other',tok,max_tokens=max_tokens)
     if budget['omitted_whole_turns'] or len(tok.encode(query).ids)+len(tok.encode(answer).ids)+4>384:raise ValueError('Whole example too long')
    except ValueError:skipped.append(ep['id']);continue
    row=dict(prompt=prompt,decoder_prompt=query,answer=answer,user=question,history=list(state['turns']),episode=ep['id']+'-'+tag,topic='source_definition' if turn==0 else 'source_example',task_type='exact_source_extraction',split=split,turn=turn+1,evidence_scope=True,source=ep['source'],context_budget=budget,all_answer_information_supplied=True)
    added.append(row);state['turns'].append(dict(user=question,assistant=answer))
  for ep in episodes:make(ep,ep['turns'][0]['answer'],ep['turns'][1]['answer'],'original')
  # Same question and headword, different explicitly supplied meaning. It must
  # follow the source rather than default to a memorized dictionary definition.
  pairs=min(8 if split=='train' else 6,len(episodes)//2)
  for i in range(pairs):
   ep,other=episodes[2*i],episodes[2*i+1];foreign=other['turns'][0]['answer'];value=foreign.split(' to ',1)[1] if ' to ' in foreign else foreign
   make(ep,ep['word'][0].upper()+ep['word'][1:]+' to '+value,ep['turns'][1]['answer'],'changed_meaning')
  out[split]+=added;audit[split]=dict(source_episodes=len(episodes),added_source_rows=len(added),counterfactual_meaning_pairs=pairs,skipped=skipped,total_rows=len(out[split]))
 keys=[{(r['prompt'],r['decoder_prompt']) for r in out[s]} for s in ('train','dev','held')];assert not(keys[0]&keys[1] or keys[0]&keys[2] or keys[1]&keys[2])
 out['audit']={'by_split':audit,'definitions_and_examples_in_encoder_input':True,'source_content_absent_from_decoder_question':True,'dialogue_quality':'Manual coherent-task review, not exact phrasing alone','extraction_quality':'Exact quoted content plus counterfactual source sensitivity','source_provenance':json.loads((w/'language-extension-20261026-v1/manifest.json').read_text(encoding='utf-8'))['source_provenance']}
 return out
