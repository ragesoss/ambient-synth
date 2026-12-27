"""The composer's calls, for other pages (ambient/compose.py).

    python3 tests/test_compose.py     writes tests/compose.json again, when an answer was meant to change
"""

import copy
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest  # noqa: E402

from ambient import compose, evolve, tunes  # noqa: E402
from ambient.engine import Engine  # noqa: E402
from ambient.room import Room  # noqa: E402
from ambient.state import MOODS, get_path, set_path  # noqa: E402

KEPT = ROOT / "tests" / "compose.json"
KEEP_THE_TUNE = ["volume", "harmony.style", "harmony.loop", "melody.style"]
every_preset = pytest.mark.parametrize("name", MOODS)


def ask(name, *given, **options):
    """A call as a page makes it: JSON there and back."""
    out = json.loads(compose.App().answer(json.dumps([name, given, options])))
    if "error" in out:
        raise compose.Invalid(out["error"])
    return out["answer"]


def at(energy, brightness):
    return {"energy": energy, "brightness": brightness}


def walk(state, steps):
    """Each step's answer, one step from another."""
    out = []
    for options in steps:
        out.append(ask("evolve", state, **options))
        state = out[-1]["state"]
    return out


def put(state, changes, side):
    """The state with each change's `from` or `to` where it belongs."""
    s = copy.deepcopy(state)
    for c in changes:
        set_path(s, c["path"], c[side])
    return s


# states, and where they are

@every_preset
def test_a_preset_is_a_state_as_json(name):
    s = ask("preset", name)
    assert s == MOODS[name] and s is not MOODS[name]
    energy, brightness = evolve.position(MOODS[name])
    assert ask("position", s) == at(energy, brightness)
    listed = next(p for p in compose.presets() if p["name"] == name)
    assert (listed["energy"], listed["brightness"]) == (energy, brightness)
    assert not listed["tune"] or listed["credit"]["text"] == tunes.TUNES[name].credit


def test_a_state_can_leave_out_what_is_as_in_the_first_one():
    assert ask("evolve", {"key": "A"}, seed=1, locks=[p["path"] for p in compose.settings()])["state"] == {**ask("evolve", {}, seed=1, locks=list(evolve.lockable()))["state"], "key": "A"}


# Evolve

@every_preset
def test_a_step_is_the_one_the_page_takes(name):
    for own in ({}, {"size": 0.9, "count": 0.4}, {"target": [0.9, 0.1], "pull": 1.0}):
        s = copy.deepcopy(MOODS[name])
        s["evolve"].update(own)
        room = Room(Engine(), s)
        room.rng.seed("evolve 5")
        room.evolve_now()
        assert ask("evolve", s, seed=5)["state"] == room.state != s
        # and the same when it is told what the state would have said
        told = {"size": s["evolve"]["size"], "changes": evolve.changes_at_once(s["evolve"]["count"]), "pull": s["evolve"]["pull"],
                "target": s["evolve"]["target"] and at(*s["evolve"]["target"])}
        assert ask("evolve", {**s, "evolve": MOODS["Dawn"]["evolve"]}, seed=5, **told)["changes"] == ask("evolve", s, seed=5)["changes"]


def test_the_same_call_has_the_same_answer_and_leaves_what_it_was_given():
    s, options = ask("preset", "Mode Collapse"), {"target": at(0.7, 0.2), "changes": 3, "size": 0.6, "locks": ["key"]}
    before = copy.deepcopy(s)
    first = [compose.evolve(s, seed=i, **options) for i in range(12)]
    assert s == before and options["locks"] == ["key"]
    assert [compose.evolve(s, seed=i, **options) for i in reversed(range(12))] == first[::-1]
    assert len({json.dumps(a["state"], sort_keys=True) for a in first}) > 9
    assert compose.evolve(s, seed="7", **options) == compose.evolve(s, seed=7.0, **options) == first[7]


@every_preset
def test_the_changes_are_all_that_changed_and_undo_them(name):
    s = ask("preset", name)
    for i, a in enumerate(walk(s, [{"seed": i, "changes": 1 + i % 5, "size": i / 12} for i in range(13)])):
        assert put(s, a["changes"], "to") == a["state"] and put(a["state"], a["changes"], "from") == s
        assert [c["path"] for c in a["changes"]] == list({c["path"]: 0 for c in a["changes"]}) and all(c["text"] for c in a["changes"])
        assert len(a["changes"]) == 1 + i % 5
        assert a["position"] == ask("position", a["state"])
        s = a["state"]


def test_what_is_locked_stays():
    s = ask("preset", "Solventless Hop")
    for a in walk(s, [{"seed": i, "locks": KEEP_THE_TUNE, "changes": 4} for i in range(40)]):
        assert tunes.playing(a["state"]).name == "Solventless Hop"
        assert all(get_path(a["state"], p) == get_path(s, p) for p in KEEP_THE_TUNE)
        assert a["state"]["locks"] == ["volume"]  # its own, as they were
    free = [p["path"] for p in compose.settings() if p["evolves"]]
    for path in free:
        if path != "harmony.loop" and path != "layers.texture":
            assert [c["path"] for c in ask("evolve", s, seed=1, locks=[p for p in free if p != path])["changes"]] == [path]
    assert ask("evolve", s, seed=1, locks=free) == {"state": s, "position": ask("position", s), "changes": []}


def test_what_the_map_does_not_show_never_moves():
    still = [p["path"] for p in compose.settings() if not p["evolves"]]
    assert {"melody.pull", "melody.density"} <= set(still)
    s = ask("preset", "Cherokee Shuffle")
    other = copy.deepcopy(s)
    other["melody"] |= {"pull": 0.1, "density": 0.9}
    steps = [{"seed": i, "target": at(0.8, 0.2), "pull": 0.7, "locks": KEEP_THE_TUNE} for i in range(30)]
    a, b = walk(s, steps), walk(other, steps)
    assert [(x["changes"], x["position"]) for x in a] == [(x["changes"], x["position"]) for x in b]
    assert (a[-1]["state"]["melody"]["pull"], b[-1]["state"]["melody"]["pull"]) == (s["melody"]["pull"], 0.1)


def test_it_heads_for_its_target():
    def away(place, target):
        return ((place["energy"] - target["energy"]) ** 2 + (place["brightness"] - target["brightness"]) ** 2) ** 0.5
    ends = []
    for i, name in enumerate(MOODS):
        s, target = ask("preset", name), at(0.7, 0.3) if i % 2 else at(0.3, 0.7)
        ends.append(away(walk(s, [{"seed": k, "target": target, "pull": 1} for k in range(40)])[-1]["position"], target))
    assert sorted(ends)[len(ends) // 2] < 0.02 and max(ends) < 0.3


@pytest.mark.parametrize("call, words", [
    (lambda s: ask("preset", "Kazoo"), "no preset \"Kazoo\": there are Dawn"),
    (lambda s: ask("position", None), "a state is an object"),
    (lambda s: ask("position", {**s, "key": "H"}), "unknown key 'H'"),
    (lambda s: ask("position", {**s, "beat": {"drums": []}}), "not a state"),
    (lambda s: ask("evolve", s), "needs a seed"),
    (lambda s: ask("evolve", s, seed=None), "a number or a string"),
    (lambda s: ask("evolve", s, seed=1, step=2), "no option 'step': there are seed, size, changes, target, pull, locks"),
    (lambda s: ask("evolve", s, seed=1, size=50), "size is a number from 0 to 1, not 50"),
    (lambda s: ask("evolve", s, seed=1, pull=None), "pull is a number from 0 to 1, not null"),  # NaN, as JSON has it
    (lambda s: ask("evolve", s, seed=1, changes=0), "changes is a number from 1 to 39"),
    (lambda s: ask("evolve", s, seed=1, changes=2.5), "a whole number"),
    (lambda s: ask("evolve", s, seed=1, target=[0.5, 0.5]), "{ energy, brightness }"),
    (lambda s: ask("evolve", s, seed=1, target=at(1.5, 0.5)), "a target's energy"),
    (lambda s: ask("evolve", s, seed=1, locks="key"), "a list"),
    (lambda s: ask("evolve", s, seed=1, locks=["fiddle"]), "cannot lock 'fiddle'"),
])
def test_what_makes_no_sense_is_refused_in_words(call, words):
    with pytest.raises(compose.Invalid, match=None) as e:
        call(ask("preset", "Dawn"))
    assert words in str(e.value)


def test_the_readme_says_what_it_answers():
    said = (ROOT / "README.md").read_text(encoding="utf-8")
    as_js = lambda x: re.sub(r'"(\w+)":', r"\1:", json.dumps(x, ensure_ascii=False)).replace("{", "{ ").replace("}", " }")
    s = ask("preset", "Solventless Hop")
    step = ask("evolve", s, seed=6, target=at(0.8, 0.3), pull=1)
    for x in (ask("position", s), step["position"], step["changes"]):
        assert as_js(x) in said, as_js(x)
    assert f"the {len(MOODS)} presets" in said and f"the {len(compose.settings())} settings" in said

    # there and back
    s = ask("preset", "Cherokee Shuffle")
    here = ask("position", s)
    way = [{k: here[k] + (to - here[k]) * i / 24 for k, to in at(0.6, 0.3).items()} for i in range(25)]
    end = walk(s, [{"seed": f"there and back {i}", "target": t, "pull": 1, "locks": KEEP_THE_TUNE} for i, t in enumerate(way + way[::-1])])[-1]
    off = sum((end["position"][k] - here[k]) ** 2 for k in here) ** 0.5
    assert f"states[50] is {off:.2f} from the start on the map, and {len(evolve.diff(s, end['state']))} of its settings" in said


# the answers written down

def answers() -> dict:
    """For every preset, a digest of a path from it: the same seeds must go on giving the same music."""
    out = {}
    for i, name in enumerate(MOODS):
        steps = [{"seed": f"{name} {k}", "size": k / 10, "changes": 1 + k % 3, **({"target": at(k / 10, 1 - k / 10), "pull": k / 10} if i % 2 else {})}
                 for k in range(11)]
        text = json.dumps(walk(ask("preset", name), steps), sort_keys=True)
        out[name] = hashlib.sha256(text.encode()).hexdigest()[:12]
    return {"evolve": out}


def test_the_answers_are_the_ones_written_down():
    """If they are not, somebody's path no longer leads where it did. compose-1.js says so by its `version`."""
    assert answers() == json.loads(KEPT.read_text())


if __name__ == "__main__":
    KEPT.write_text(json.dumps(answers(), indent=1) + "\n")
