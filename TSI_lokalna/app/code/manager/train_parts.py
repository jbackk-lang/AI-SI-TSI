"""Reuse the fixed protocol of the elementary reader with a new, separate course."""
from pathlib import Path
import train_foundations as trainer
from parts_reader import PartsReader,LABELS

DESCRIPTIONS={
'vertex':(['Jest punktem','Nie jest odcinkiem lecz punktem','To punkt na brzegu figury','Stanowi punkt figury','Ma zerowy wymiar','Określa jedno położenie'],['spotykają się w nim dwa sąsiednie boki','jest wspólnym końcem sąsiednich boków','łączy końce dwóch sąsiednich boków','dwa sąsiednie boki mają w nim koniec','jest wspólnym punktem dwóch sąsiednich boków','sąsiednie boki spotykają się właśnie w nim']),
'side':(['Jest odcinkiem na brzegu wielokąta','To prosty fragment brzegu wielokąta','Stanowi odcinek brzegu figury','Jest prostym odcinkiem na brzegu','Należy do brzegu wielokąta jako odcinek','Biegnie po brzegu wielokąta'],['łączy dwa kolejne wierzchołki','ma końce w kolejnych wierzchołkach','jego końce są kolejnymi wierzchołkami','jest połączeniem kolejnych wierzchołków','kończy się w dwóch kolejnych wierzchołkach','łączy wierzchołki sąsiadujące ze sobą']),
'base':(['Jest wybranym bokiem figury','To bok wybrany jako odniesienie','Stanowi wybrany bok trójkąta','Jest bokiem przyjętym jako odniesienie','Wybieramy ten bok figury','Przyjmujemy jeden z boków za odniesienie'],['do jego prostej odnosimy wysokość','względem niego mierzymy wysokość','nie musi być na dole rysunku','wysokość odnosimy do prostej zawierającej ten bok','po obrocie nadal może pełnić tę samą rolę','wysokość jest prostopadła do prostej zawierającej ten bok']),
'height':(['Jest odcinkiem prostopadłym do prostej zawierającej podstawę','Pada prostopadle na prostą zawierającą podstawę','Stanowi prostopadły odcinek do prostej podstawy','Ma kierunek prostopadły do prostej podstawy','Tworzy kąt prosty z prostą podstawy','Opada pod kątem prostym na prostą podstawy'],['wychodzi z przeciwległego wierzchołka trójkąta','łączy przeciwległy wierzchołek z prostą podstawy','zaczyna się w wierzchołku naprzeciw podstawy','prowadzi od przeciwległego wierzchołka do prostej podstawy','biegnie z wierzchołka naprzeciw wybranego boku','jest poprowadzony z przeciwległego wierzchołka']),
'unknown':(['Jest punktem i nie jest punktem','Jest odcinkiem i nie jest odcinkiem','Jest prostopadły i nie jest prostopadły','Ma końce i nie ma końców','Jest na brzegu i nie jest na brzegu','Ma zerowy wymiar i dodatnią długość'],['warunki dotyczą tego samego obiektu','oba warunki mają zachodzić naraz','wszystkie warunki muszą być jednocześnie spełnione','mowa o jednym obiekcie i jednoczesnych warunkach','oba opisy dotyczą jednej figury naraz','warunki odnoszą się do tej samej figury'])}

if __name__=='__main__':
    trainer.OUT=Path(__file__).parent/'parts_artifacts';trainer.LABELS=LABELS;trainer.DESCRIPTIONS=DESCRIPTIONS;trainer.Reader=PartsReader
    trainer.main()
