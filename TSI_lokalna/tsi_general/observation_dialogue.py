"""Ask for observations that distinguish the remaining explanations."""
from dataclasses import dataclass
import math
import re

from water_curiosity import choose, load

STATE = "observation_dialogue_v1"


@dataclass(frozen=True)
class Observation:
    question: str
    readings: tuple


@dataclass(frozen=True)
class Scenario:
    observations: dict
    hypotheses: tuple


SCENARIOS = {
    "glass": Scenario(
        {
            "side": Observation("Po której stronie szklanki są krople: na zewnątrz czy wewnątrz?",
                                (("outside", r"na zewnątrz|zewnętrzn\w* stron"), ("inside", r"wewnątrz|wewnętrzn\w* stron|w środku"))),
            "spill": Observation("Czy wcześniej rozlał się napój?",
                                 (("yes", r"rozlał\w* się|rozlał\w* napój"), ("no", r"nic się nie rozlało|napój się nie rozlał"))),
        },
        (
            ({"side": "outside", "spill": "no"}, "Skraplanie pary z powietrza jest prawdopodobnym wyjaśnieniem kropli na zimnym szkle."),
            ({"side": "outside", "spill": "yes"}, "Rozlany napój może odpowiadać za krople na zewnętrznej stronie. Na zimnym szkle może też skraplać się para."),
            ({"side": "inside"}, "Krople wewnątrz mogą pochodzić z napoju, jego rozprysku albo ze skraplania pary wewnątrz szklanki."),
        ),
    ),
    "boiling": Scenario(
        {
            "bubbles": Observation("Czy pęcherzyki powstają w wodzie i unoszą się stale, czy widać tylko parę nad powierzchnią?",
                                   (("continuous", r"(?:pęcherzyki|bąbelki).{0,30}(?:stale|unoszą|w całej)|(?<!nie )\bbulgocze"), ("surface", r"tylko par[ęa]|bez pęcherzyków|nie ma pęcherzyków|nie bulgocze"))),
        },
        (
            ({"bubbles": "continuous"}, "Stałe tworzenie się pęcherzyków pary w cieczy wskazuje na wrzenie."),
            ({"bubbles": "surface"}, "Sama para nad powierzchnią jest zgodna z parowaniem. Nie potwierdza wrzenia."),
        ),
    ),
    "plant_light": Scenario(
        {
            "growth": Observation("Czy nowe przyrosty wyginają się w stronę okna, czy przechyliła się cała roślina, łącznie ze starszą częścią?",
                                  (("light", r"(?:now[ey]\w*|młod\w*).{0,25}(?:przyrost\w*|pęd\w*).{0,45}(?:do okna|w stronę okna|do światła|w stronę światła)"),
                                   ("whole", r"cał[ay]\w* (?:roślin\w*|pęd\w*).{0,30}(?:przechylił\w*|pochylił\w*)|przechylił\w* się cał[ay]\w* roślin\w*"))),
            "support": Observation("Czy doniczka stoi prosto i podłoże trzyma roślinę stabilnie?",
                                   (("stable", r"doniczka stoi prosto|podłoże jest stabilne"), ("tilted", r"doniczka się przechyliła|doniczka jest krzywo|podłoże się osunęło"))),
        },
        (
            ({"growth": "light", "support": "stable"}, "Wyginanie nowych przyrostów ku światłu pasuje do fototropizmu. Jedna obserwacja wskazuje na tę możliwość, ale jej nie dowodzi."),
            ({"growth": "light", "support": "tilted"}, "Nowe przyrosty skierowane ku światłu pasują do fototropizmu. Przechylenie doniczki może jednocześnie zmieniać położenie całej rośliny."),
            ({"growth": "whole", "support": "stable"}, "Przechylenie całej rośliny nie wystarcza do rozpoznania fototropizmu. Możliwe są między innymi utrata podparcia pędu i wcześniejszy kierunek wzrostu."),
            ({"growth": "whole", "support": "tilted"}, "Przechylona doniczka lub osunięte podłoże mogą wyjaśniać przechylenie całej rośliny bez zmiany kierunku jej wzrostu."),
        ),
    ),
}


def read_observations(scenario, text):
    result = {}
    for key, observation in scenario.observations.items():
        matches = [value for value, pattern in observation.readings if re.search(pattern, text, re.I)]
        if len(matches) == 1:
            result[key] = matches[0]
    return result


def select_question(scenario, possible, known, policy_path=None):
    # Expected reduction in uncertainty under equal weight for the remaining hypotheses.
    choices = {}
    for key in scenario.observations.keys() - known.keys():
        if any(key not in conditions for conditions, _ in possible):
            continue
        groups = {}
        for conditions, _ in possible:
            value = conditions.get(key)
            groups[value] = groups.get(value, 0) + 1
        size = len(possible)
        choices[key] = math.log2(size) - sum(count / size * math.log2(count) for count in groups.values())
    # Preserve the authored observation order when two questions offer equal gain.
    key = max(scenario.observations, key=lambda item: choices.get(item, -1))
    if choices.get(key, 0) <= 0:
        return None
    if policy_path is None or not policy_path.is_file():
        return key
    import torch
    from water_curiosity import load_question_policy
    candidates = [item for item in scenario.observations if choices.get(item, 0) > 0]
    features = [[choices[item] / math.log2(len(possible)), .9, .4, .2, 0, 0] for item in candidates]
    features.append([0, 1, 0, 0, 0, 1])
    policy = load_question_policy(policy_path)
    with torch.inference_mode():
        selected = int(policy(torch.tensor(features, dtype=torch.float32)).argmax())
    return candidates[selected] if selected < len(candidates) else None


def scenario_for(root, text):
    if re.search(r"\b(?:roślin\w*|kwiat\w*|pęd\w*)\b", text, re.I) and re.search(
        r"\b(?:okn\w*|światł\w*)\b", text, re.I
    ) and re.search(r"\b(?:rośn\w*|wzrost\w*|przechyl\w*|pochyl\w*|wygin\w*|przyrost\w*|wygią\w*)\b", text, re.I):
        return "plant_light"
    path = root / "data/woda-wybor-pytania.json"
    if not path.is_file():
        return None
    if re.search(r"szklan\w*|kub\w*",text,re.I) and re.search(r"kropl\w*|mokr\w*|wilgo\w*",text,re.I):
        if re.search(r"na zewnątrz|wewnątrz|zewnętrzn|wewnętrzn",text,re.I):
            return "glass"
    if re.search(r"garn\w*|kuchenc\w*",text,re.I) and read_observations(SCENARIOS["boiling"],text):
        return "boiling"
    selected = choose(text, load(path))
    return {0:"glass",1:"boiling"}.get(selected)


def reply(app, text, data, session):
    if data.get("mode", "auto") != "auto" or data.get("use_material") or data.get("response_language") == "en":
        return None
    current = app.store.state(session, STATE) or {}
    detected = scenario_for(app.root, text)
    key = detected or current.get("scenario")
    if key not in SCENARIOS:
        return None
    scenario = SCENARIOS[key]
    found = read_observations(scenario, text)
    if current and current.get("scenario") == key and not found and detected is None:
        app.store.state(session, STATE, {})
        return None
    known = dict(current.get("known", {})) if current.get("scenario") == key else {}
    known.update(found)
    possible = [(conditions, answer) for conditions, answer in scenario.hypotheses
                if all(conditions.get(name, value) == value for name, value in known.items())]
    base = dict(answer_language="pl", observation_scenario=key, observations=known)
    if not possible:
        app.store.state(session, STATE, {})
        return dict(base, status="observation_unresolved", answer="Te obserwacje nie pasują razem do żadnego z rozpatrywanych wyjaśnień.")
    if len(possible) == 1:
        app.store.state(session, STATE, {})
        return dict(base, status="observation_explanation", answer=possible[0][1])
    policy_path = app.root / "data/curiosity-006.pt"
    ask = select_question(scenario, possible, known, policy_path)
    if ask is None:
        app.store.state(session, STATE, {})
        return dict(base, status="observation_unresolved", answer="Te obserwacje nadal pozostawiają kilka możliwych wyjaśnień.")
    app.store.state(session, STATE, {"scenario":key,"known":known})
    return dict(base, status="observation_question", answer="Jedna obserwacja pomoże rozróżnić możliwe wyjaśnienia.",
                follow_up_question=scenario.observations[ask].question, missing_observation=ask, curiosity_model="006" if policy_path.is_file() else None)
