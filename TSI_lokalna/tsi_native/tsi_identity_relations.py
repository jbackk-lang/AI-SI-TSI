"""First relation lesson. Unknown operands are explicit in this formal notation."""
def identity_data():
    def rows(pairs):
        return [dict(text=f'REL ternary EQ {a} {b}',answer='U' if '?' in (a,b) else 'T' if a==b else 'F') for a,b in pairs]
    train=rows([('a','a'),('b','b'),('c','c'),('d','d'),
        ('a','b'),('b','a'),('c','d'),('d','c'),
        ('?','a'),('a','?'),('?','b'),('b','?')])
    dev=rows([('a','a'),('b','b'),('c','c'),('d','d'),
        ('a','c'),('c','a'),('b','d'),('d','b'),
        ('?','c'),('c','?'),('?','d'),('d','?')])
    held=rows([('e','e'),('f','f'),('g','g'),('h','h'),
        ('e','f'),('f','e'),('g','h'),('h','g'),
        ('?','e'),('e','?'),('?','h'),('h','?')])
    return dict(train=train,dev=dev,held=held)
