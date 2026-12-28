"""Training-only source/answer pairing; no response replacement at inference."""
import torch
from torch.nn import functional as F
from dialogue_generator_20261101 import pack,logits
from source_context_curriculum_20261101 import FAMILIES,paired_rows,assessment_cases

def conversational(row,full_sentence=False):
 body=row['text'].rsplit('\n',1)[0][5:]
 family,names,questions,_=next(f for f in FAMILIES if f[0]==row['topic'])
 canonical=row['question'].replace('Podaj czas:','Ile trwa').replace('Podaj godzinę:','Kiedy jest')
 index=questions.index(canonical) if canonical in questions else None
 label=names[index] if index is not None else 'Odpowiedź'
 answer=label+': '+row['answer']+'.' if row['answer_present'] else 'Brak tej informacji w danych.'
 if full_sentence:
  verb='trwa' if label in ('Gotowanie','Przygotowanie','Postój') else 'kosztuje' if label in ('Prąd','Woda') else 'jest o' if label in ('Spotkanie','Wyjazd','Powrót','Odjazd','Przyjazd') else 'wynosi'
  answer=f'{label} {verb} {row["answer"]}.' if row['answer_present'] else 'W danych brakuje informacji potrzebnej do odpowiedzi.'
 return dict(source='U: '+body+'\n'+row['question']+'?\nA:',answer=answer)

def rich_cases(pair,full_sentence=True):
 seed=pair[0];body=seed['text'].rsplit('\n',1)[0]
 _,names,questions,_=next(f for f in FAMILIES if f[0]==seed['topic'])
 facts=list(seed['slots'].items());cases=[]
 for name,slot in facts:
  question=questions[names.index(name)]
  row={**seed,'question':question,'text':body+'\n'+question+'?',
       'answer':slot['value'],'answer_present':True,'start':slot['start']}
  case=conversational(row,full_sentence)
  case['context_tracks']=dict(facts=seed['slots'],question_scope=name,missing=False)
  cases.append(case)
 both=dict(source='U: '+body[5:]+'\nPodaj obie podane wartości wraz z ich znaczeniem?\nA:',
  answer=' '.join(r['answer'] for r in cases),context_tracks=dict(facts=seed['slots'],question_scope='both',missing=False))
 missing=conversational(pair[1],full_sentence)
 missing['context_tracks']=dict(facts=seed['slots'],question_scope=pair[1]['question'],missing=True)
 return cases+[both,missing]

def grounded_pairs(rng,full_sentence=False,rich_context=False):
 pair=paired_rows(rng,2,two_fields=rich_context)
 return rng.sample(rich_cases(pair,full_sentence),2) if rich_context else [conversational(r,full_sentence) for r in pair]

def scores(model,rows):
 s,p,t=pack(rows,next(model.parameters()).device)
 prediction=logits(model,s,p)
 token=F.cross_entropy(prediction.transpose(1,2),t,ignore_index=-100,reduction='none')
 mask=t!=-100
 nll=token.sum(1)/mask.sum(1)
 weights=mask.float()*(1.+2.*(t==2))
 balanced=(token*weights).sum(1)/weights.sum(1)
 return nll,balanced

def loss(model,rows):
 correct,balanced=scores(model,rows)
 indices=[];usable=[]
 for i,row in enumerate(rows):
  candidates=[j for j,other in enumerate(rows) if j!=i and other['answer']!=row['answer']]
  indices.append(candidates[0] if candidates else i);usable.append(bool(candidates))
 wrong=[{**row,'source':rows[j]['source']} for row,j in zip(rows,indices)]
 mismatched,_=scores(model,wrong)
 valid=torch.tensor(usable,device=correct.device,dtype=torch.bool)
 ranking=F.softplus(.1+correct[valid]-mismatched[valid]).mean() if valid.any() else correct.sum()*0
 return balanced.mean()+.5*ranking,dict(correct=correct.mean().detach(),mismatched=mismatched.mean().detach(),ranking=ranking.detach())

def held_grounded(full_sentence=False,rich_context=False):
 cases=assessment_cases()
 return rich_cases(cases[:2],full_sentence) if rich_context else [conversational(r,full_sentence) for r in cases[:4]]
