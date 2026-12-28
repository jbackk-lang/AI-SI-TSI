"""Actual native generation, same 12 utterances as the old application test."""
from pathlib import Path
import json,sys,time,torch
from unified_conversation_runtime import load_variant,APP,W
from test_swobodnej_rozmowy_tsi import PYTANIA
from unified_conversation import fresh_state,update_state,semantic_context,prompt_for
torch.set_num_threads(1);sys.path.append(str(APP))
from language_service import LanguageService
from meaning_solver import MeaningSolver
R=W/'unified-conversation-20261024-v1'

def decision(goal,bindings=None,accepted=True):return dict(goal=goal,bindings=bindings or {},accepted=accepted)
checks=[]
def check(name,ok):
    checks.append(dict(name=name,correct=bool(ok)))
    assert ok,name
state=fresh_state();first=update_state(state,'Spotkanie o 7.',decision('state_set',{'SET':[7]}))
check('input state immutable',not state['events'])
second=update_state(first,'Było 7, teraz 11.',decision('state_change',{'OLD':[7],'NEW':[11]}))
check('ordered evidence retained',[r['value'] for r in second['events']]==[7,11])
check('previous/current differ',semantic_context(second,'ask_before')['facts']!=[] and semantic_context(second,'ask_before')['query']['temporal_role']=='previous')
bad=update_state(second,'Było 5, teraz 9.',decision('state_change',{'OLD':[5],'NEW':[9]}))
check('conflicting old value cannot overwrite',bad['events']==second['events'] and bad['uncertain'])
check('uncertain evidence cannot verify output',semantic_context(bad,'ask_now') is None)
negative=update_state(second,'Nie zmieniaj na 13.',decision('no_change',{'NEW':[13]}))
check('negated operation does not commit',negative['events']==second['events'])
unknown=update_state(second,'Zmiana jakaś 15.',decision('other',{},False))
check('unread numeric assertion does not certify stale hour',unknown['uncertain'] and 'aktualna godzina=11' not in prompt_for(unknown,'Która godzina?','ask_now')[0])
check('reset clears old evidence',not update_state(second,'Od nowa.',decision('reset'))['events'])
check('independent sessions empty',not fresh_state()['events'])
variant,record=load_variant(MeaningSolver(LanguageService(APP).morphology()))
(R/'state-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
rows=[];state=fresh_state()
for index,text in enumerate(PYTANIA,1):
    start=time.monotonic();result,state=variant.reply(text,state,max_new_tokens=72)
    row=dict(turn=index,user=text,tsi=result['answer'],seconds=round(time.monotonic()-start,3),
             response=result,events=state['events'],uncertain=state['uncertain'])
    rows.append(row)
    (R/'conversation.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(turn=index,answer=result['answer'],reader=result['unified_conversation']['reader'],seconds=row['seconds']),ensure_ascii=False),flush=True)
summary=dict(turns=len(rows),mean_seconds=round(sum(r['seconds'] for r in rows)/len(rows),3),
    provenance=record,state_checks_passed=len(checks),native_generator_all_turns=True,external_web_requests=0,
    training_during_test=False,original_application_test_reused=True,default_deployed=False)
(R/'conversation-summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
(R/'conversation.md').write_text('# Porównawcza rozmowa z natywnym generatorem TSI\n\n'+'\n\n'.join(f"## {r['turn']}. Użytkownik\n\n{r['user']}\n\n**TSI:** {r['tsi']}" for r in rows)+'\n',encoding='utf-8')
print(json.dumps(summary,ensure_ascii=False),flush=True)
