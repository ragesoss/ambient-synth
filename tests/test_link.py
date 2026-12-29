"""A link to what is set (ambient/link.py): whoever opens it has the same."""

import copy
import json
import random

import pytest

from ambient import evolve, genres, link, metres, tunes
from ambient.app import App
from ambient.state import DEFAULT, MOODS, merge, surprise, whole


def there_and_back(state, what=None):
    its = link.of(state)
    back, lost = link.read(its["preset"], json.loads(json.dumps(its["settings"])))
    assert not lost and not link._differs(link._shared(back), link._shared(state)), (what, its)
    assert link.of(back) == its, what
    return its


def test_a_preset_has_its_name_and_nothing_else():
    for name, state in MOODS.items():
        assert there_and_back(state) == {"preset": name, "settings": {}}
    assert link.of(DEFAULT) == {"preset": None, "settings": {}}


def test_a_tune_in_another_metre_is_the_tune_and_the_metre():
    seen = 0
    for t in list(tunes.TUNES):
        for genre in (None, *genres.GENRES):
            for word in metres.WORDS.values():
                if state := whole(f"{t} in {word}" + (f", {genre}" if genre else "")):
                    its = there_and_back(state)
                    assert its["preset"] == (f"{t}, {genre}" if genre else t) and list(its["settings"]) == ["metre"]
                    seen += 1
    assert seen > 40


def test_what_is_changed_the_most_is_in_words():
    state = merge(MOODS["Red Wing, dub"], {"key": "F#", "shape": {"tempo": 0.46}, "evolve": {"rate": 0.4}})
    assert there_and_back(state) == {"preset": "Red Wing, dub", "settings": {"key": "Gb", "tempo": "96", "evolve": "40"}}
    assert there_and_back(merge(MOODS["Red Wing, dub"], {"family": "just"}))["settings"] == {"tuning": "just"}


def test_anything_else_is_in_a_code():
    r = random.Random(3)
    for i in range(60):
        state = copy.deepcopy(MOODS[r.choice(list(MOODS))])
        for _ in range(r.randint(1, 8)):
            state = evolve.step_detailed(state, r, 0.3, 1, None, 0.5)[0] or state
        there_and_back(state, i)
        there_and_back(surprise(state, r, r.choice([None, "equal"])), i)


def test_a_tune_with_a_chord_changed_is_still_that_tune():
    state = copy.deepcopy(MOODS["Red Wing"])
    state["harmony"]["loop"][3]["chord"] = 6
    its = there_and_back(state)
    assert its["preset"] == "Red Wing" and list(its["settings"]) == ["set"]


@pytest.mark.parametrize("code", ["", "nonsense", "q", "####", link._packed({"a": "x" * 60_000}), link._packed([1]), "é", "A" * 100_000])
def test_a_code_that_is_none_is_left_out(code):
    state, lost = link.read("Dawn", {"set": code, "key": "E"})
    assert lost == 1 and state == {**MOODS["Dawn"], "key": "E"}


def test_what_is_not_known_here_does_not_lose_the_rest():
    code = link._packed({"shape": {"space": 0.9, "smell": 1}, "layers": {"pad": {"voice": "No such voice", "level": 0.2}}, "moon": 3, "tones": 5, "melody": 7})
    state, lost = link.read("Dawn", {"set": code, "tempo": "nan", "metre": "11", "key": "H", "tuning": "sour", "evolve": "much", "study": "Glider"})
    assert lost == 10
    assert state["shape"]["space"] == 0.9 and state["layers"]["pad"] == {**MOODS["Dawn"]["layers"]["pad"], "level": 0.2}


def ask(app, method, path, body=None):
    return json.loads(app.request(0.0, 0.0, method, path, json.dumps(body) if body else None))


def test_whoever_opens_it_keeps_what_is_theirs():
    app = App()
    ask(app, "PATCH", "/api/state", {"volume": 0.2, "locks": {"key": True, "volume": True}, "evolve": {"rate": 0.3}})
    data = ask(app, "POST", "/api/link", {"preset": "Red Wing", "settings": {"key": "B", "tempo": "96"}})["data"]
    state = data["state"]
    assert (state["volume"], state["key"], state["evolve"]["rate"], state["shape"]["tempo"], data["lost"]) == (0.2, DEFAULT["key"], 0.3, 0.46, 0)
    assert data["link"] == {"preset": "Red Wing", "settings": {"key": DEFAULT["key"], "tempo": "96", "evolve": "30"}}
    assert data["evolving"]["history"][0]["what"] == "Link: Red Wing"
    assert ask(app, "POST", "/api/link", {"preset": "Nothing"})["status"] == 404
    assert ask(app, "POST", "/api/link", {"preset": "Dawn", "settings": [1]})["status"] == 400
