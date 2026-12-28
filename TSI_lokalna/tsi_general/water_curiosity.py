"""Choose a missing observation for an ordinary conversation about water."""
from functools import lru_cache
import json
import math
import re

from water_answer_model import vector

SCENARIOS = (
    (r"\b(?:szklan\w*|kub\w*|naczyni\w*)\b", r"wewnątrz|zewnątrz|zewnętrzn|wewnętrzn",
     "same krople nie wskazują jeszcze, skąd pochodzi woda.",
     "Czy krople są na zewnętrznej, czy na wewnętrznej stronie szklanki?"),
    (r"\b(?:garn\w*|kuchenc\w*|czajni\w*)\b", r"pęcherzyk|bulgocz|bąbelk",
     "sama para nie wystarcza do stwierdzenia wrzenia.",
     "Czy w wodzie powstają pęcherzyki pary, czy widać tylko parę nad powierzchnią?"),
    (r"\b(?:roślin\w*|kwiat\w*)\b", r"(?:ziemi\w*|podłoż\w*|gleb\w*).{0,24}(?:mok\w*|such\w*|przemocz\w*)",
     "więdnięcie może mieć więcej niż jedną przyczynę.",
     "Czy ziemia przy korzeniach jest sucha, wilgotna czy przemoczona?"),
)


@lru_cache(maxsize=4)
def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def choose(text, parameters):
    normalized = text.casefold()
    features = vector(normalized)
    scores = [
        bias + sum(w for w, x in zip(weights, features) if x)
        for bias, weights in zip(parameters["bias"], parameters["weights"])
    ]
    order = sorted(range(len(scores)), key=scores.__getitem__, reverse=True)
    chosen, runner_up = order[:2]
    confidence = 1 / sum(math.exp(score - scores[chosen]) for score in scores)
    if chosen >= len(SCENARIOS) or confidence < .52 or scores[chosen] - scores[runner_up] < .25:
        return None
    anchor, known, _, _ = SCENARIOS[chosen]
    if not re.search(anchor, normalized):
        return None
    return chosen


@lru_cache(maxsize=1)
def load_question_policy(path):
    import torch
    model = torch.nn.Sequential(torch.nn.Linear(6, 16), torch.nn.ReLU(), torch.nn.Linear(16, 1))
    model.load_state_dict(torch.load(path, map_location="cpu", weights_only=True))
    return model.eval()


def ask_for_observation(root, known):
    import torch
    path = root / "data/curiosity-006.pt"
    if not path.is_file():
        return not known
    policy = load_question_policy(path)
    # Same feature order as in train.py. The anchored water scenarios each
    # identify one observation the user can directly check.
    candidates = torch.tensor([
        [0, 1, 0, 0, known, 1],
        [.85, .90, .40, .20, known, 0],
        [.10, .65, .45, .40, known, 0],
    ], dtype=torch.float32)
    with torch.inference_mode():
        return int(policy(candidates).squeeze(-1).argmax()) == 1


def reply(root, text, data):
    if data.get("mode", "auto") != "auto" or data.get("use_material") or data.get("response_language") == "en":
        return None
    path = root / "data/woda-wybor-pytania.json"
    if not path.is_file():
        return None
    index = choose(text, load(path))
    if index is None:
        return None
    _, known, reason, question = SCENARIOS[index]
    observed = bool(re.search(known, text.casefold()))
    if not ask_for_observation(root, observed):
        return None
    return dict(
        status="water_missing_observation",
        answer="Żeby to rozstrzygnąć, potrzebuję jednej obserwacji. " + reason.capitalize(),
        follow_up_question=question,
        answer_language="pl",
        missing_observation=index,
        curiosity_model="006" if (root / "data/curiosity-006.pt").is_file() else None,
    )
