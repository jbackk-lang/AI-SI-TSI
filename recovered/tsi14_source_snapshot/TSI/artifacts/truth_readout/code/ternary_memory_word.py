"""Research codec: State252 address plus four explicit T/F/U fields.

PC_TIMDR reserves addresses 252..255 for control. They are preserved here.
This NEW 16-bit record uses the upper eight bits for four two-bit truth tags.
It does not claim Node256 currently implements a packed 256-bit word.
Fact values, entity bindings and original sources stay in the evidence store.
"""
from dataclasses import dataclass
from types import MappingProxyType

FIELDS=('actor','relation','object','value')
CODES=MappingProxyType({'U':0b00,'F':0b01,'T':0b10})
STATES=MappingProxyType({v:k for k,v in CODES.items()})
CONTROLS=MappingProxyType({'RESET':252,'NULL':253,'OVER_TAU':254,'OVER_DELTA_S':255})

@dataclass(frozen=True)
class TruthWord:
 address:int
 actor:str
 relation:str
 object:str
 value:str

def pack(address,states):
 if type(address) is not int or not 0<=address<252:raise ValueError('Fact address must be 0..251; control addresses are reserved')
 if not isinstance(states,dict) or set(states)!=set(FIELDS):raise ValueError('Provide actor, relation, object and value truth tags')
 word=address
 for i,field in enumerate(FIELDS):
  value=states[field]
  if type(value) is not str or value not in CODES:raise ValueError('Truth tags must be T, F or U')
  word|=CODES[value]<<(8+2*i)
 return word

def unpack(word):
 if type(word) is not int or not 0<=word<=65535:raise ValueError('Expected an unsigned 16-bit word')
 address=word&255
 if address>=252:raise ValueError('Control word is not evidence')
 values=[]
 for i in range(4):
  code=(word>>(8+2*i))&3
  if code not in STATES:raise ValueError('Reserved 11 truth tag: incomplete or invalid record')
  values.append(STATES[code])
 return TruthWord(address,*values)

def pack_control(name):
 if name not in CONTROLS:raise ValueError('Unknown control code')
 return CONTROLS[name]

def unpack_control(word):
 for name,value in CONTROLS.items():
  if type(word) is int and word==value:return name
 raise ValueError('Not an unmodified control word')

def supported(word):
 row=unpack(word)
 # Unknown and contradicted roles must not become a confirmed statement.
 return all(getattr(row,field)=='T' for field in FIELDS)
