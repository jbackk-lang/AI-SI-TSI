"""User-authorized known-word vector substitution; no answer/operation rules."""
from word_context_expansion import WordContextExpansion
PL_EN={'Podaj':'Give','wartość':'value','negację':'negation','Oblicz':'Calculate','i':'and','lub':'or','albo':'xor','Jeżeli':'If','to':'then','równoważność':'equivalence','Na':'On','podstawie':'basis','pamięci':'memory','po':'after','czym':'which','podaj':'give','wynik':'result'}
EN_PL={v:k for k,v in PL_EN.items()}
class EnglishWordVectorSwap(WordContextExpansion):
 def vectors(self,words):return super().vectors([EN_PL.get(w,w) for w in words])
