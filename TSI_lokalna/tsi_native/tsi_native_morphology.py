"""Local Morfeusz dependency, kept outside system and existing application files."""
import importlib.util,os,sys
from pathlib import Path

class NativeMorphology:
    def __init__(self,root):
        root=Path(root).resolve()
        self.dll_directory=os.add_dll_directory(str(root))
        sys.path.insert(0,str(root))
        try:
            spec=importlib.util.spec_from_file_location('_tsi_private_polish_matrices',root/'polish_matrices.py')
            module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
            self.provider=module.PolishMatrices(root)
            self.provider.engine()
        finally:sys.path.remove(str(root))

    def lookup(self,word):return self.provider.lookup(word)
    def matrix(self,text):return self.provider.matrix(text)
