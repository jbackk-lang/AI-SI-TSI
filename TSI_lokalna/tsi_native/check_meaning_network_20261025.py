from pathlib import Path
import json,tempfile
from meaning_network import MeaningNetwork
from new_word_buffer import NewWordBuffer
W=Path(__file__).resolve().parent;R=W/'meaning-network-20261025';checks=[]
network=MeaningNetwork(W);network.path=R/'network.sqlite';network.forms=W/'offline-dictionary-v1/dictionary.sqlite'
def check(name,condition):
 assert condition,name
 checks.append(name)
castle=network.lookup('zamek');building=next(r for r in castle if 'budynek warowny' in r['glosses']);lock=next(r for r in castle if any('mechanizm' in g for g in r['glosses']))
check('meanings_separate',building['id']!=lock['id'])
check('sense_scoped_synonyms',any(e['target']=='warownia' for e in building['edges']) and not any(e['target']=='warownia' for e in lock['edges']))
check('topics_preserved','architecture' in building['topics'] and 'technology' in lock['topics'])
check('inflection_links_to_meanings',building['id'] in {r['id'] for r in network.lookup('zamku')})
check('source_paths',all(r['path'][-1]['value']==r['source'] for r in castle))
check('unknown_has_no_invented_meaning',not network.lookup('glipqwertz'))
check('polysemy_not_auto_selected',network.propose('zamek','')['needs_clarification'])
check('context_ranks_lock',network.propose('zamek','drzwi klucz')['suggested_sense']==lock['id'])
check('context_ranks_building',network.propose('zamek','hrabia budynek')['suggested_sense']==building['id'])
check('names_and_places_separate',len({r['lexeme_id'] for r in network.lookup('Kuba')})>=2)
fake_page='== zamek ({{język polski}}) ==\n{{znaczenia}}\n: (1.1) [[budynek]] warowny\n: (1.2) [[mechanizm]] w drzwiach\n{{odmiana}}\n'
def fetch(url):return json.dumps({'parse':{'title':'zamek','wikitext':{'*':fake_page}}}).encode(),'utf-8',url,'application/json'
path=R/'buffer-tests.sqlite';buffer=NewWordBuffer(W,path,fetch);buffer.network=network
owner='test-owner';identifier=buffer.add(owner,'zamek','klucz do drzwi',topic='dom')
check('word_buffer_persistent',NewWordBuffer(W,path).status(owner)['entries'][0]['word']=='zamek')
buffer.check_online(owner,identifier);entry=buffer.status(owner)['entries'][0]
check('web_proposals_keep_senses',len(entry['candidates'])==2 and entry['selected'] is None)
buffer.choose(owner,identifier,entry['candidates'][1]['id']);selected=buffer.selected_for(owner,'zamek','dom')
check('selected_meaning_scoped',selected['meaning']['sense_key']=='1.2' and buffer.selected_for(owner,'zamek','inny') is None)
check('profiles_isolated',not buffer.status('foreign')['entries'])
try:buffer.choose('foreign',identifier,entry['candidates'][0]['id'])
except ValueError:check('foreign_profile_cannot_choose',True)
else:raise AssertionError('Foreign choice')
buffer.check_online(owner,identifier);check('rechecking_preserves_selection',buffer.selected_for(owner,'zamek','dom')==selected)
buffer.define(owner,identifier,'Znaczenie użytkownika w tym temacie.');check('user_definition_provenance',buffer.selected_for(owner,'zamek','dom')['meaning']['source']=='user_definition')
buffer.undo(owner,identifier);check('undo_restores_selected_sense',buffer.selected_for(owner,'zamek','dom')==selected)
unknown=buffer.add(owner,'glipqwertz',topic='projekt');buffer.define(owner,unknown,'Nazwa lokalnego elementu.');check('new_word_can_be_learned_as_local_definition',buffer.selected_for(owner,'glipqwertz','projekt')['meaning']['glosses']==['Nazwa lokalnego elementu.'])
def offline(url):raise OSError('offline')
buffer.fetcher=offline;buffer.check_online(owner,unknown);check('offline_keeps_user_definition',buffer.selected_for(owner,'glipqwertz','projekt')['meaning']['source']=='user_definition')
name=buffer.add(owner,'Zorg','imię bohatera',kind='name');check('new_names_have_own_type',next(r for r in buffer.status(owner)['entries'] if r['id']==name)['kind']=='name')
result=dict(passed=len(checks),total=len(checks),checks=checks,network_manifest=json.loads((R/'manifest.json').read_text()),neural_training=False,production_changed=False)
(R/'checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(dict(passed=len(checks),total=len(checks))))
