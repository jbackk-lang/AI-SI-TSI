"""Evaluation rubric only. Never produces or replaces a TSI response."""
import re
def correct_answer(row,answer,ended=True):
    if not ended:return False
    gold=' '.join(row['answer'].strip().split()).casefold()
    value=' '.join(answer.strip().split()).casefold()
    if value==gold:return True
    color=re.fullmatch(r'plecak (.+?) jest (czerwony|niebieski|zielony|żółty)[.!]?',gold)
    if color:
        owner,hue=map(re.escape,color.groups())
        return bool(re.fullmatch(rf'plecak {owner} (?:jest {hue}|ma kolor {hue})[.!]?',value))
    meeting=re.fullmatch(r'spotkanie jest o (\d+)[.!]?',gold)
    current=re.fullmatch(r'aktualna godzina to (\d+)[.!]?',gold)
    previous=re.fullmatch(r'poprzednia godzina to (\d+)[.!]?',gold)
    if meeting:
        hour=re.escape(meeting[1])
        return bool(re.fullmatch(rf'(?:spotkanie|zebranie) (?:jest|będzie|rozpocznie się|zacznie się|zaczyna się|odbędzie się) o {hour}[.!]?',value))
    if current:
        hour=re.escape(current[1])
        return bool(re.fullmatch(rf'aktualna godzina (?:to|jest) {hour}[.!]?',value))
    if previous:
        hour=re.escape(previous[1])
        return bool(re.fullmatch(rf'(?:poprzednia|stara) godzina (?:to|była) {hour}[.!]?',value))
    return False

if __name__=='__main__':
    cases=[('Spotkanie jest o 14.','Aktualna godzina to 14.',False),('Aktualna godzina to 14.','Spotkanie jest o 14.',False),('Spotkanie jest o 14.','Zebranie zacznie się o 14.',True),('Spotkanie jest o 14.','Poprzednia godzina to 14.',False),('Poprzednia godzina to 14.','Spotkanie jest o 14.',False),('Spotkanie jest o 11.','Spotkanie jest o 11111.',False),('Spotkanie jest o 9.','Spotkanie jest o 19.',False),('Spotkanie jest o 9.','Spotkanie jest o 9 lub 19.',False),('Spotkanie jest o 9.','Spotkanie nie jest o 9.',False),('Poprzednia godzina to 9.','Stara godzina była 9.',True),('Plecak Jana jest zielony.','Plecak Jana ma kolor zielony.',True),('Plecak Jana jest zielony.','Plecak Ani jest zielony.',False),('Plecak Jana jest zielony.','Plecak Jana jest czerwony.',False),('Plecak Jana jest zielony.','Plecak Jana jest zielony lub czerwony.',False)]
    for gold,answer,expected in cases:assert correct_answer({'answer':gold},answer)==expected,(gold,answer)
    assert not correct_answer({'answer':'Spotkanie jest o 14.'},'Spotkanie jest o 14.',False)
    print('15 answer-rubric checks passed: equivalents accepted; wrong owner/value/time role, negation, repetition and ambiguity rejected.')
