"""Backward-compatible optional semantic channel; old 13 channels untouched."""
import ast,shutil
from pathlib import Path
ROOT=Path(__file__).parent
def main():
    path=ROOT/'source_lexical_features_20261101.py';source=path.read_text(encoding='utf-8')
    marker=' def semantic_matrix(self,source):'
    assert marker not in source
    source+='''\n def semantic_matrix(self,source):
  if not hasattr(self,'semantic_dictionary'):
   from dictionary_semantics_20261102 import DictionarySemantics
   self.semantic_dictionary=DictionarySemantics(self.lexicon)
  return self.semantic_dictionary.matrix(source)
'''
    ast.parse(source)
    backup=ROOT/'backups/before-dictionary-semantics-20261102';backup.mkdir(parents=True,exist_ok=True)
    if not (backup/path.name).exists():shutil.copy2(path,backup/path.name)
    path.write_text(source,encoding='utf-8')
    path=ROOT/'context_span_reader_20261101.py';source=path.read_text(encoding='utf-8')
    source=source.replace('dialogue_pointer=False,**config):','dialogue_pointer=False,semantic_dictionary=False,**config):',1)
    source=source.replace("  if dialogue_conditioned:self.config['dialogue_conditioned']=True", "  if semantic_dictionary:self.config['semantic_dictionary']=True\n  if dialogue_conditioned:self.config['dialogue_conditioned']=True",1)
    anchor="   self.context_reader['lexical']=nn.Linear(self.lexical_features.width,width,bias=False)"
    assert source.count(anchor)==1
    source=source.replace(anchor,anchor+"\n   if semantic_dictionary:\n    from dictionary_semantics_20261102 import DIMENSIONS\n    self.context_reader['semantic']=nn.Linear(DIMENSIONS,width,bias=False)\n    nn.init.zeros_(self.context_reader['semantic'].weight)",1)
    anchor="   lexical=self.context_reader['lexical'](features)"
    replacement=anchor+"\n   if self.config.get('semantic_dictionary'):\n    semantic=self.lexical_features.semantic_matrix(source)\n    if self.disable_lexical_features:semantic.zero_()\n    lexical=lexical+self.context_reader['semantic'](semantic)"
    assert source.count(anchor)==1;source=source.replace(anchor,replacement,1)
    source=source.replace('upgrade_dialogue_pointer=False):','upgrade_dialogue_pointer=False,upgrade_semantics=False):',1)
    source=source.replace(" lexical_width=13 if upgrade_relations else width.shape[1] if width is not None else 9", " lexical_width=max(13,width.shape[1] if width is not None else 0) if upgrade_relations else width.shape[1] if width is not None else 9",1)
    source=source.replace(" if upgrade_dialogue_pointer:config['dialogue_pointer']=True", " if upgrade_semantics:config['semantic_dictionary']=True\n if upgrade_dialogue_pointer:config['dialogue_pointer']=True",1)
    anchor="and not (upgrade_dialogue_pointer and 'dialogue_copy_gate.weight' not in states))"
    assert source.count(anchor)==1
    source=source.replace(anchor,"and not (upgrade_dialogue_pointer and 'dialogue_copy_gate.weight' not in states) and not (upgrade_semantics and 'context_reader.semantic.weight' not in states))",1)
    ast.parse(source)
    if not (backup/path.name).exists():shutil.copy2(path,backup/path.name)
    path.write_text(source,encoding='utf-8')
    print('Optional dictionary-definition channel installed; old models keep their existing path.')
if __name__=='__main__':main()
