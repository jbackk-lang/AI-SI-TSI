import shutil,json
import pytest
import meaning_lexicon as lex
from box_semantics import parse_box

def test_teaching_expands_real_parser(tmp_path,monkeypatch):
    path=tmp_path/'dictionary.json';data=lex.read();data['concepts']['top']['forms']=[word for word in data['concepts']['top']['forms'] if word not in ('dekiel','dekla','deklem')];path.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8');monkeypatch.setattr(lex,'PATH',path)
    before=lex.stats()['written_forms']
    result=lex.teach('top',['dekiel','dekla','deklem'],'Jawna lekcja: dekiel oznacza pokrywkę pudełka.')
    assert result['written_forms']==before+3
    for phrase,present,value in [('z deklem',True,'52'),('bez dekla',False,'46'),('dodaj dekiel',True,'52'),('nie pomijaj dekla',True,'52'),('nie uwzględniaj dekla',False,'46')]:
        parsed=parse_box('Powierzchnia pudełka 2x3x4 cm z dnem, '+phrase)
        assert parsed['status']=='modeled',parsed
        assert parsed['frame']['faces']['top'] is present
        assert parsed['solutions'][0]['result']==value
        assert any(row['concept']=='top' for row in parsed['recognized_words'])
    lex.teach('top',['dekiel'],'powtórzenie');assert lex.stats()['written_forms']==before+3

@pytest.mark.parametrize('concept,forms,source',[('top',['dno'],'sprzeczna lekcja'),('top',['deneczko'],'sprzeczna odmiana'),('unknown',['nowe'],'brak definicji'),('top',['nazwa'],'')])
def test_invalid_lesson_does_not_change_dictionary(tmp_path,concept,forms,source):
    path=tmp_path/'dictionary.json';shutil.copyfile(lex.PATH,path);before=path.read_bytes()
    with pytest.raises(ValueError):lex.teach(concept,forms,source,path)
    assert path.read_bytes()==before

def test_meaning_is_exposed_not_just_number():
    rows=lex.explain('Nie pomijaj przykrywki.')
    assert {row['concept'] for row in rows}=={'negation','exclude','top'}
    assert lex.stats()['unrestricted_language_understanding'] is False
