from pathlib import Path
import copy,json,re
from types import SimpleNamespace
from adaptive_conversation_context import build_prompt
W=Path(__file__).resolve().parent;R=W/'dialogue-evidence-20261024-v1'
class WordTokens:
 def encode(self,text):return SimpleNamespace(ids=re.findall(r'\w+|[^\w\s]',text))
tok=WordTokens();checks=[]
def check(name,condition):
 checks.append(dict(name=name,passed=bool(condition)));assert condition,name
s=dict(events=[],uncertain=[],version=0,turns=[],relational=[{'source':'Ola ma niebieski plecak.'},{'source':'Marek ma zielony rower.'},{'source':'Anna ma czerwony zeszyt.'}])
original=copy.deepcopy(s);p,b=build_prompt(s,'Jaki kolor ma plecak Oli?','relation',tok)
check('older_fact_retained_when_capacity_available','Ola ma niebieski plecak.' in p)
check('all_three_facts_retained',b['retained_facts']==3 and b['omitted_whole_facts']==0)
check('source_state_not_changed',s==original)
s['turns']=[dict(user='Wiadomość '+str(i),assistant='Odpowiedź '+str(i)) for i in range(7)]
p,b=build_prompt(s,'Jaki kolor ma plecak Oli?','relation',tok)
check('more_than_four_turns_retained',b['retained_turns']==7)
for i in range(30):s['relational'].append({'source':f'Dodatkowy wątek {i} o niezależnym wydarzeniu.'})
original=copy.deepcopy(s);p,b=build_prompt(s,'Jaki kolor ma plecak Oli?','relation',tok,max_tokens=48)
check('relevant_old_fact_selected_under_pressure','Ola ma niebieski plecak.' in p)
check('real_token_budget_respected',len(tok.encode(p).ids)<=48)
check('omissions_reported',b['omitted_whole_facts']>0 and b['omitted_whole_turns']>0)
check('no_deleted_persistent_entries',s==original)
check('current_question_unchanged',p.endswith('Użytkownik: Jaki kolor ma plecak Oli?'))
check('no_answer_fabricated_into_sources','Odpowiedź' not in p.split('Użytkownik:')[0])
try:build_prompt(s,'Zbyt długa wiadomość '*100,'relation',tok,max_tokens=20)
except ValueError:check('overflow_explicit_instead_of_silent_truncation',True)
else:check('overflow_explicit_instead_of_silent_truncation',False)
data=json.loads((R/'data.json').read_text(encoding='utf-8'))
for row in data['train']+data['held_out']:
 check('training_facts_present',row['source'] in row['prompt'] and row['source'] in row['decoder_prompt'])
result=dict(correct=sum(c['passed'] for c in checks),total=len(checks),checks=checks)
(R/'adaptive-context-checks.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in result.items() if k!='checks'}))
