"""Supplementary learned arithmetic reader. Core TSI models are never modified.

One candidate per data revision; held-out labels never enter optimisation.
The reader predicts expression structure, then binds the numbers in the new text.
"""
import ast
import hashlib
import json
import math
import re
from collections import Counter
from fractions import Fraction

DIM = 2048
CONFIDENCE = .93
SIMILARITY = .45
NUMBER = re.compile(r'(?<![\w.])[-+]?\d{1,9}(?:[.,]\d{1,6})?(?!\w|\.\d)')
WORDS = re.compile(r'[^\W\d_]+', re.UNICODE)
FORBIDDEN = re.compile(r'\b(nie|bez|zamiast|albo|jeśli|jezeli|jeżeli|gdy|warunek|równanie|równania|koło|okrąg|trójkąt|prostokąt|kwadrat|macierz|całka)\b', re.I)


def reading(text):
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 512:
        raise ValueError('Opis musi mieć od 1 do 512 znaków.')
    if FORBIDDEN.search(text):
        raise ValueError('Ten dodatkowy czytnik nie obsługuje negacji, warunków ani innych dziedzin.')
    matches = list(NUMBER.finditer(text))
    if not 2 <= len(matches) <= 4:
        raise ValueError('Lekcja wymaga 2–4 jawnych, różnych liczb i wzoru z tymi liczbami.')
    values = [Fraction(m.group().replace(',', '.')) for m in matches]
    if len(set(values)) != len(values):
        raise ValueError('Powtórzone wartości nie pozwalają jednoznacznie nauczyć kolejności argumentów.')
    cursor = 0
    parts = []
    for i, match in enumerate(matches):
        parts += [text[cursor:match.start()], f' slot{i} ']
        cursor = match.end()
    parts.append(text[cursor:])
    masked = ' '.join(''.join(parts).casefold().split()).strip(' .?!')
    # No unassigned numbers, variables, mathematical constraints or markup.
    residue = re.sub(r'slot[0-3]', '', masked)
    if re.search(r'[\d=<>*/^()\[\]{}:;]', residue):
        raise ValueError('Nieprzypisany zapis lub dodatkowy warunek w opisie.')
    words = set(WORDS.findall(re.sub(r'slot[0-3]', '', masked)))
    if len(words) < 1:
        raise ValueError('Brakuje opisu działania.')
    return masked, values, words


def template(expected, values):
    from semantic_matrix import expression_matrix, evaluate, normalize
    evaluate(expression_matrix(expected))
    tree = ast.parse(normalize(expected)[0], mode='eval')
    used = set()

    def visit(node):
        if isinstance(node, ast.Constant) or isinstance(node, ast.UnaryOp) and isinstance(node.operand, ast.Constant):
            value = Fraction(ast.unparse(node))
            if value not in values:
                raise ValueError('Wzór zawiera liczbę niewystępującą jawnie w opisie.')
            index = values.index(value)
            used.add(index)
            return f'slot{index}'
        if isinstance(node, ast.BinOp) and type(node.op) in (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow):
            op = {ast.Add: '+', ast.Sub: '-', ast.Mult: '*', ast.Div: '/', ast.Pow: '**'}[type(node.op)]
            return '(' + visit(node.left) + op + visit(node.right) + ')'
        if isinstance(node, ast.UnaryOp) and type(node.op) in (ast.USub, ast.UAdd):
            return '(' + ('-' if isinstance(node.op, ast.USub) else '+') + visit(node.operand) + ')'
        raise ValueError('Pierwszy etap uczy wzorów liczbowych, bez zmiennych i ukrytych stałych.')

    result = visit(tree.body)
    if used != set(range(len(values))):
        raise ValueError('Nie wszystkie liczby z opisu występują we wzorze.')
    return result


def example(row):
    masked, values, words = reading(row['text'])
    return dict(row, masked=masked, label=template(row['expected'], values), words=sorted(words),
                arity=len(values))


def features(masked):
    tokens = re.findall(r'slot[0-3]|[^\W\d_]+', masked)
    keys = ['w:' + w for w in tokens] + ['p:' + ' '.join(tokens[i:i+2]) for i in range(len(tokens)-1)]
    compact = ' ' + masked + ' '
    keys += ['c:' + compact[i:i+n] for n in (3, 4, 5) for i in range(len(compact)-n+1)]
    result = Counter()
    for key in keys:
        digest = hashlib.blake2b(key.encode(), digest_size=8).digest()
        result[int.from_bytes(digest[:4], 'little') % DIM] += 1 if digest[4] & 1 else -1
    norm = math.sqrt(sum(v*v for v in result.values())) or 1
    return {i: v/norm for i, v in result.items() if v}


def predict(model, text):
    try:
        masked, values, words = reading(text)
        if not words.issubset(set(model['vocabulary'])):
            return None
        vector = features(masked)
        prototypes = [{int(k): x for k, x in p.items()} for p in model['prototypes']]
        similarities = [sum(v * p.get(i, 0) for i, v in vector.items()) for p in prototypes]
        similarity = max(similarities, default=0)
        if similarity < SIMILARITY:
            return None
        logits = [bias + sum(row[i]*v for i, v in vector.items()) for row, bias in zip(model['weights'], model['bias'])]
        largest = max(logits)
        probabilities = [math.exp(x-largest) for x in logits]
        total = sum(probabilities)
        best = max(range(len(logits)), key=logits.__getitem__)
        confidence = probabilities[best]/total
        label = model['labels'][best]
        if confidence < CONFIDENCE or set(re.findall(r'slot\d+', label)) != {f'slot{i}' for i in range(len(values))}:
            return None
        expression = re.sub(r'slot(\d+)', lambda m: '(' + str(values[int(m[1])]) + ')', label)
        from semantic_matrix import expression_matrix, evaluate
        result = evaluate(expression_matrix(expression))
        return dict(result, reader='learned_correction_reader', learned_interpretation=True,
                    confidence=confidence, similarity=similarity, learned_template=label,
                    scope='Odczyt z zatwierdzonych poprawek.')
    except (ValueError, KeyError, TypeError, IndexError, OverflowError):
        return None


def fit(training):
    import torch
    torch.set_num_threads(1)
    # Local generator; no change to the RNG or weights of the running TSI process.
    generator = torch.Generator().manual_seed(173)
    labels = sorted({r['label'] for r in training})
    x = torch.zeros((len(training), DIM))
    for index, row in enumerate(training):
        for key, value in features(row['masked']).items():
            x[index, key] = value
    y = torch.tensor([labels.index(row['label']) for row in training])
    weight = (torch.randn((len(labels), DIM), generator=generator)*.001).requires_grad_()
    bias = torch.zeros(len(labels), requires_grad=True)
    optimizer = torch.optim.Adam([weight, bias], lr=.08, weight_decay=.0001)
    for _ in range(240):
        optimizer.zero_grad()
        loss = torch.nn.functional.cross_entropy(x @ weight.T + bias, y)
        loss.backward()
        optimizer.step()
    return {'schema': 'tsi.correction_reader/1', 'labels': labels, 'weights': weight.detach().tolist(),
            'bias': bias.detach().tolist(), 'vocabulary': sorted(set().union(*(set(r['words']) for r in training))),
            'prototypes': [features(r['masked']) for r in training],
            'probes': [{k: r[k] for k in ('id', 'text', 'expected')} for r in training]}


def assess(model, holdout, previous=None):
    from semantic_matrix import run
    accepted = correct = improved = regressions = 0
    details = []
    for row in holdout:
        candidate = predict(model, row['text'])
        builtin = run({'mode': 'auto', 'text': row['text']})
        baseline = builtin if builtin.get('rows') else predict(previous, row['text']) if previous else None
        def matches(result):
            if not result or not result.get('expression'):
                return False
            try:
                return template(result['expression'], reading(row['text'])[1]) == row['label']
            except ValueError:
                return False
        good = matches(candidate)
        before = matches(baseline)
        accepted += bool(candidate)
        correct += good
        improved += good and not before
        regressions += before and not good
        details.append({'id': row['id'], 'correct': good, 'answered': bool(candidate), 'baseline_correct': before})
    old_regressions = []
    if previous:
        for row in previous.get('probes', []):
            old = predict(previous, row['text'])
            new = predict(model, row['text'])
            if old and (not new or new['expression'] != old['expression']):
                old_regressions.append(row['id'])
    # Negative controls contain altered meanings, added clauses and domain changes.
    negatives = ['nie dodaj 3 i 8', 'dodaj 3 i 8 jeśli wynik jest dodatni',
                 'dodaj 3 i 8 oraz oblicz pole koła', 'dodaj 3 i 8 zamiast mnożyć',
                 'liczby 3 i 8 spełniają równanie x=4', '3 8', 'dodaj 3 i 3']
    false_answers = [text for text in negatives if predict(model, text)]
    gate = correct/len(holdout) >= .9 and correct == accepted and improved > 0 and not regressions and not old_regressions and not false_answers
    return {'passed': gate, 'holdout': len(holdout), 'correct': correct, 'accepted': accepted,
            'improved': improved, 'regressions': regressions, 'old_regressions': old_regressions,
            'negative_false_answers': false_answers, 'details': details,
            'policy': 'co najmniej 90% poprawnych odczytów; zero błędnych zaakceptowanych; poprawa; brak wykrytej regresji',
            'limits': 'Mały odłożony sprawdzian nie dowodzi rozumienia dowolnego tekstu.'}
