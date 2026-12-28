"""Independent evaluation only: new values, units, labels and field order."""
CASES=[
 ('Podaj pole','Pole: 117 cm². Obwód: 46 cm.','117 cm²'),
 ('Podaj pole','Obwód: 46 cm. Pole: 117 cm².','117 cm²'),
 ('Podaj obwód','Pole: 117 cm². Obwód: 46 cm.','46 cm'),
 ('Podaj wysokość','Pole: 117 cm². Obwód: 46 cm.',None),
 ('Ile kosztuje prąd','Woda: 93 zł. Prąd: 157 zł.','157 zł'),
 ('Ile kosztuje prąd','Prąd: 157 zł. Woda: 93 zł.','157 zł'),
 ('Ile wynosi czynsz','Prąd: 157 zł. Woda: 93 zł.',None),
 ('Kiedy jest powrót','Powrót: 21:35. Wyjazd: 06:15.','21:35'),
 ('Kiedy jest powrót','Wyjazd: 06:15. Powrót: 21:35.','21:35'),
 ('Kiedy jest spotkanie','Wyjazd: 06:15. Powrót: 21:35.',None),
 ('Ile trwa gotowanie','Czas gotowania: 2 godz. 13 minut.','2 godz. 13 minut'),
 ('Ile trwa przygotowanie','Czas gotowania: 2 godz. 13 minut.',None),
 ('Jaka jest średnia','Minimum: 0,7 mV. Średnia: 4,6 mV.','4,6 mV'),
 ('Jakie jest minimum','Średnia: 4,6 mV. Minimum: 0,7 mV.','0,7 mV'),
 ('Ile wynosi rata','Rata: 483 zł. Saldo: 2007 zł.','483 zł'),
 ('Ile wynosi saldo','Rata: 483 zł. Saldo: 2007 zł.','2007 zł'),
 ('Podaj termin','Rata: 483 zł. Saldo: 2007 zł.',None),
]

def check(model):
 from context_span_reader_20261101 import read_source
 outputs=[]
 for question,context,expected in CASES:
  result=read_source(model,question,context)
  exact=result.get('status')=='not_found' if expected is None else result.get('status')=='read' and result.get('text')==expected
  outputs.append(dict(question=question,context=context,expected=expected,result=result,exact=exact))
 return dict(exact=sum(x['exact'] for x in outputs),total=len(outputs),outputs=outputs,
   used_for_gradients=False,expected_answers_sent_to_inference=False,
   scope='short labeled sources; includes new units, wording and budget labels')
