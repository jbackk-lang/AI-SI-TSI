"""Isolated Polish-language TSI H512 candidate."""
from copy import copy
from pathlib import Path
import re

import torch
from torch import nn

from language import LANGUAGE_OPERATORS
from logic_engine import TSILogic
from network import collate
from tsi import LABELS, TSI


# Full standalone commands only. The digit requirement narrows the experimental
# identifier grammar and avoids treating ordinary words as identifiers.
NAME = r"[A-Za-z][A-Za-z0-9_-]{0,31}"
FRAMES = {
    "READ": ("Podaj wartość", "Odczytaj stan", "Odczytaj wartość", "Podaj stan"),
    "EQUIV": ("Podaj równoważność", "Sprawdź równoważność",
              "Oceń równoważność", "Ustal równoważność"),
}
SCOPE = {
    op: re.compile(
        r"\s*(?:" + "|".join(map(re.escape, prefixes)) + r")\s+"
        + rf"(?P<a>{NAME})" + (rf"\s+i\s+(?P<b>{NAME})" if op == "EQUIV" else "")
        + r"[.!?]?\s*", re.IGNORECASE
    )
    for op, prefixes in FRAMES.items()
}


def scope(text):
    for op, pattern in SCOPE.items():
        match = pattern.fullmatch(text)
        if match is None:
            continue
        names = tuple(match.groupdict().values())
        if any(not re.search(r"[0-9]", name) for name in names):
            return None
        if max(map(len, names)) > 16:
            return op, tuple(match.span(key) for key in match.groupdict())
    return None


class Pointer(nn.Module):
    def __init__(self, width):
        super().__init__()
        self.network = nn.Sequential(nn.LayerNorm(width), nn.Linear(width, 32),
                                     nn.GELU(), nn.Linear(32, 2))

    def forward(self, states):
        return self.network(states).transpose(1, 2)


def simulate(text, op, tokens, baseline, proposed):
    frame = scope(text)
    if frame is None or frame[0] != op:
        return baseline
    spans = {(start, end): i for i, (_, start, end) in enumerate(tokens)}
    result = list(baseline)
    for head, span in enumerate(frame[1]):
        target = spans.get(span)
        if target is not None and len(tokens[target][0]) > 16 and proposed[head] == target:
            result[head] = target
    return tuple(result)


class PolishInterpreter:
    def __init__(self, baseline, operators, parameters):
        self.baseline = baseline
        self.operators = operators
        self.heads = []
        for state in parameters["pointers"]:
            head = Pointer(parameters["width"]).eval()
            head.load_state_dict(state)
            self.heads.append(head)
        if len(self.heads) != 3:
            raise ValueError("Invalid pointer bundle")
        self.guard_read = True
        self.retry_read = True
        self.guard_operators = True

    def __getattr__(self, name):
        return getattr(self.baseline, name)

    def __call__(self, *args, **kwargs):
        return self.baseline(*args, **kwargs)

    def trainable_state(self):
        return self.baseline.trainable_state()

    def interpret(self, text):
        return self.interpret_batch([text])[0]

    def interpret_batch(self, texts):
        results = self._interpret_with_retry(texts)
        if not self.guard_operators:
            return results
        alternatives = []
        for i, (text, result) in enumerate(zip(texts, results)):
            normalized = self._normalize_read(text)
            frame = scope(normalized)
            if frame is None or frame[0] != "READ":
                continue
            start, end = frame[1][0]
            name = normalized[start:end]
            prefix = normalized[:start].strip()
            if prefix.isupper() or (result["operator"] == "READ" and result["arguments"] == [name]):
                continue
            canonical = next((p for p in FRAMES["READ"] if p.casefold() == prefix.casefold()), None)
            if canonical is not None and canonical != prefix:
                alternatives.append((i, canonical + " " + normalized[start:], name))
        if alternatives:
            proposed = self._interpret_with_retry([text for _, text, _ in alternatives])
            for (i, _, name), result in zip(alternatives, proposed):
                if result["operator"] == "READ" and result["arguments"] == [name]:
                    results[i] = result
        return results

    def _interpret_with_retry(self, texts):
        results = self._interpret_batch(texts)
        if not self.retry_read:
            return results
        retries = []
        for i, (text, result) in enumerate(zip(texts, results)):
            normalized = self._normalize_read(text) if self.guard_read else text
            frame = scope(normalized)
            if frame is None or frame[0] != result["operator"]:
                continue
            operator, spans = frame
            names = [normalized[start:end] for start, end in spans]
            if result["arguments"] == names:
                continue
            missing = None
            if operator == "EQUIV":
                mismatches = [j for j, (actual, expected) in
                              enumerate(zip(result["arguments"], names)) if actual != expected]
                if len(mismatches) != 1:
                    continue
                missing = mismatches[0]
                start, end = spans[missing]
                if end - start <= 16:
                    continue
            stripped = normalized.rstrip()
            if stripped.endswith("."):
                continue
            alternative = stripped.rstrip("!?") + "."
            if len(alternative) <= 160 and scope(alternative) == frame:
                retries.append((i, alternative, operator, names, missing))
        if retries:
            alternatives = self._interpret_batch([entry[1] for entry in retries])
            for (i, _, operator, names, missing), result in zip(retries, alternatives):
                if result["operator"] != operator or result["arguments"] != names:
                    continue
                if missing is not None:
                    original = results[i]
                    arguments = list(original["arguments"])
                    arguments[missing] = names[missing]
                    results[i] = dict(original, arguments=arguments)
                else:
                    results[i] = result
        return results

    @torch.no_grad()
    def _interpret_batch(self, texts):
        if self.guard_read:
            texts = [self._normalize_read(text) for text in texts]
        if not any(scope(text) for text in texts):
            return self.baseline.interpret_batch(texts)
        ops, pointers, tokens = self.baseline(texts)
        states = self.baseline.context_states["expansion_sequence"]
        scores = [head(states) for head in self.heads]
        results = []
        for j, (text, words) in enumerate(zip(texts, tokens)):
            op = self.operators[int(ops[j].argmax())]
            original = tuple(pointers[j].argmax(dim=-1).tolist())
            frame = scope(text) if self.guard_read or self.guard_operators else None
            if self.guard_operators and frame and frame[0] == "EQUIV" and op != "EQUIV":
                spans = frame[1]
                if all(end - start > 16 for start, end in spans):
                    for score in scores[:2]:
                        indices = tuple(score[j, :, :len(words)].argmax(dim=-1).tolist())
                        if tuple(words[i][1:] for i in indices) == spans:
                            results.append(dict(operator="EQUIV", arguments=[words[i][0] for i in indices],
                                                scope="learned word-level single instruction"))
                            break
                    else:
                        indices = None
                    if indices is not None:
                        continue
            accepted = None
            if self.guard_read and op != "READ" and frame is not None and frame[0] == "READ":
                span = frame[1][0]
                eligible_scores = scores if text[:span[0]].isupper() else scores[:2]
                for score in eligible_scores:
                    index = int(score[j, 0, :len(words)].argmax())
                    if words[index][1:] == span:
                        op = "READ"
                        accepted = index
                        break
            old, new = [
                simulate(text, op, words, original,
                         tuple(score[j, :, :len(words)].argmax(dim=-1).tolist()))
                for score in scores[:2]
            ]
            indices = tuple(b if a == base else a for a, b, base in zip(old, new, original))
            if accepted is not None:
                indices = (accepted,)
            count = 1 if op in ("READ", "NOT") else 2
            results.append(dict(operator=op, arguments=[words[i][0] for i in indices[:count]],
                                scope="learned word-level single instruction"))
        return results

    @staticmethod
    def _normalize_read(text):
        # Keep the original length check and leave non-READ inputs untouched.
        if len(text) > 160:
            return text
        normalized = re.sub(r"[ \t]+", " ", text)
        frame = scope(normalized)
        return normalized if frame is not None and frame[0] == "READ" else text


def absent_long(facts, query, legacy_limit):
    return len(query) > legacy_limit and all(name != query for name, _ in facts)


class ExtendedMemory(TSI):
    def __init__(self, source):
        self.legacy = source
        self.legacy_limit = source.contract["max_name"]
        self.contract = dict(source.contract, max_name=32)
        self.checkpoint_sha256 = source.checkpoint_sha256
        self.model = copy(source.model)
        self.model.max_name = 32

    def legacy_input(self, facts, query):
        return len(query) <= self.legacy_limit and all(
            len(name) <= self.legacy_limit for name, _ in facts
        )

    def reply(self, facts, query):
        if self.legacy_input(facts, query):
            return self.legacy.reply(facts, query)
        if not absent_long(facts, query, self.legacy_limit):
            return super().reply(facts, query)
        if len(facts) > self.contract["max_facts"]:
            raise ValueError("Too many facts for this frozen TSI contract")
        mapping = {**{label: i for i, label in enumerate(LABELS)}, "falsz": 1}
        records = [(n, mapping[v] if isinstance(v, str) else v) for n, v in facts]
        collate([dict(facts=records, query=query)], self.contract["max_name"])
        return dict(
            name="timderSI", short_name="TSI", answer=LABELS[2],
            probabilities=dict(zip(LABELS, (0.0, 0.0, 1.0))),
            memory_attention=[0.0] * max(1, len(records)) + [1.0],
            verified=False, scope="structured facts and query name",
            checkpoint_sha256=self.checkpoint_sha256,
        )


class ExtendedLogic(TSILogic):
    def __init__(self, source):
        self.legacy = source
        self.base = ExtendedMemory(source.base)
        self.logic = source.logic

    def evaluate(self, facts, expression):
        if not isinstance(expression, str):
            return super().evaluate(facts, expression)
        if self.base.legacy_input(facts, expression):
            return self.legacy.evaluate(facts, expression)
        if absent_long(facts, expression, self.base.legacy_limit):
            collate([dict(facts=facts, query=expression)], self.base.contract["max_name"])
            return torch.tensor([[0.0, 0.0, 1.0]])
        return super().evaluate(facts, expression)


def install_pointers(system, weights_path=None):
    """Install the compatible pointer heads on an already loaded H512."""
    path = Path(weights_path) if weights_path is not None else Path(__file__).with_name("pointers_160.pt")
    parameters = torch.load(path, map_location="cpu", weights_only=True)
    if parameters["source_sha"] != system.active_configuration["language_sha"]:
        raise ValueError("Pointer bundle does not match the installed H512")
    system.language = PolishInterpreter(system.language.eval(), LANGUAGE_OPERATORS, parameters)
    system.reasoning = ExtendedLogic(system.reasoning)
    return system
