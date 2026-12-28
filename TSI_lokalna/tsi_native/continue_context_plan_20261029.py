"""Bounded joint continuation: expanded utterance plans, with original replay.

The target is faithful emission of selected facts/roles, not a claim of general
conversation. Uses the current learning head, optimizer and RNG unchanged.
"""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import tsi_rebuild_20261028.train_plan as trainer
from tsi_rebuild_20261028.output_constructor import OutputConstructor
from tsi_rebuild_20261028.response_planner import ResponsePlanner
from tsi_rebuild_20261028.plan_decoder import prepare

original=trainer.lesson

def lesson(rng,held=False,complex=False):
    if not complex:return original(rng,held,False)
    names=('Maja','Iga','Piotr') if held else ('Ola','Jan','Ewa','Adam')
    pairs=(('ogląda','obraz'),('trzyma','mapę'),('zamyka','drzwi')) if held else (('czyta','list'),('niesie','plecak'),('rysuje','koło'),('otwiera','okno'))
    verb,obj=rng.choice(pairs)
    data=dict(subject=rng.choice(names),predicate=verb,object=obj,
        place=rng.choice(('w bibliotece','w ogrodzie') if held else ('w domu','w szkole','w biurze')),
        time=rng.choice(('po południu','przed obiadem') if held else ('rano','wieczorem','po lekcji')))
    if rng.random()<.4:data['predicate']='nie '+verb
    data.update(second_subject=rng.choice(names),second_predicate=rng.choice(('odpoczywa','rozmawia') if held else ('pracuje','czeka','śpi')))
    include=list(data)
    # Unselected old facts must not leak into the new utterance.
    data.update(previous_person='Tomasz',previous_time='wczoraj')
    instructions=dict(include=include,roles={'second_subject':'subject','second_predicate':'predicate'},groups=[
        {'fields':['subject','predicate','object','place','time']},
        {'fields':['second_subject','second_predicate'],'connector':', a '}])
    pairs=list(data.items());rng.shuffle(pairs);data=dict(pairs)
    constructor=OutputConstructor();plan=ResponsePlanner().build(data,instructions)
    if plan['status']!='planned':raise ValueError(plan)
    source,matrix=constructor.compile(data,plan['steps']);target=constructor(source,matrix)
    expected=bytes(v-4 for v in target[:-1].tolist()).decode()
    return dict(data=data,instructions=instructions,expected=expected,prepared=prepare(source,matrix,target=target))

trainer.lesson=lesson
if __name__=='__main__':trainer.main()
