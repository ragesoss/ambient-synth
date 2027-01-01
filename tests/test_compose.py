"""The composer's calls, for other pages (ambient/compose.py).

    python3 tests/test_compose.py     writes tests/compose.json again, when an answer was meant to change
"""

import copy
import hashlib
import inspect
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest  # noqa: E402

from ambient import calls, compose, evolve, material, music, score, tunes  # noqa: E402
from ambient.engine import Engine  # noqa: E402
from ambient.room import Room  # noqa: E402
from ambient.state import MOODS, get_path, set_path  # noqa: E402
from turns import a_few, turn  # noqa: E402

KEPT = ROOT / "tests" / "compose.json"
KEEP_THE_TUNE = ["volume", "harmony.style", "harmony.loop", "melody.style"]
every_preset = a_few("name", MOODS, 16)


def ask(name, *given, **options):
    """A call as a page makes it: JSON there and back."""
    out = json.loads(calls.App().answer(json.dumps([name, given, options])))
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
    t = {**tunes.TUNES, **tunes.ARRANGED}.get(name)
    assert (listed["tune"], listed["genre"]) == (t is not None, t and t.genre) and (not t or listed["credit"]["text"] == t.credit)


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
        if path not in ("harmony.loop", "layers.texture", "melody.line"):
            assert [c["path"] for c in ask("evolve", s, seed=1, locks=[p for p in free if p != path])["changes"]] == [path]
    assert ask("evolve", s, seed=1, locks=free) == {"state": s, "position": ask("position", s), "changes": []}


def test_what_the_map_does_not_show_never_moves():
    still = [p["path"] for p in compose.settings() if not p["evolves"]]
    assert {"melody.pull", "melody.density"} <= set(still)
    s = ask("preset", "Cognitive Surrender")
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
    for i, name in enumerate(turn("its target", MOODS, 16)):
        s, target = ask("preset", name), at(0.7, 0.3) if i % 2 else at(0.3, 0.7)
        ends.append(away(walk(s, [{"seed": k, "target": target, "pull": 1} for k in range(40)])[-1]["position"], target))
    assert sorted(ends)[len(ends) // 2] < 0.02 and max(ends) < 0.3


# the tunes

# as (part, bars, the earlier phrase it plays again): the parts' letters, the beats in a bar, beats a minute
FORMS = {
    "Em's Dash": ("AABB", 4, 133.4, [(0, 4, None), (1, 4, 0), (2, 4, None), (3, 4, 2)]),
    "Cedar Point Reel": ("AABB", 4, 180, [(0, 4, None), (0, 4, None), (1, 4, 0), (1, 4, 1), (2, 4, None), (2, 4, None), (3, 4, 4), (3, 4, 5)]),
    "Chatbot Psychosis": ("ABC", 4, 170, [(0, 4, None), (0, 4, 0), (1, 4, None), (1, 4, None), (2, 4, None), (2, 4, 3)]),
    "Cognitive Surrender": ("AB", 4, 180, [(0, 4, None), (0, 4, None), (0, 4, 0), (0, 4, None), (1, 4, None), (1, 4, None), (1, 4, None), (1, 4, 3)]),
    "Golden Land o' Dreams": ("ABCABC", 4, 180, [(0, 4, None), (0, 4, None), (0, 4, None), (1, 4, None), (1, 4, None), (1, 5, None),
                                              (2, 4, None), (2, 4, None), (2, 6, None), (3, 4, 0), (3, 4, 1), (3, 4, 2),
                                              (4, 4, 3), (4, 4, 4), (4, 5, 5), (5, 4, 6), (5, 4, 7), (5, 6, 8)]),
    "Lando's Wager": ("AB", 4, 120, [(0, 4, None), (0, 4, None), (1, 4, None), (1, 4, None)]),
    "Mode Collapse": ("AB", 3, 150, [(0, 4, None), (0, 4, None), (0, 4, 0), (0, 4, None), (1, 4, None), (1, 4, 0), (1, 4, 4), (1, 4, None)]),
    "Perplexity Waltz": ("ABABC", 3, 75, [(0, 4, None), (0, 4, None), (0, 4, 0), (0, 4, 1), (1, 4, None), (1, 4, None), (2, 4, 0), (2, 4, 1),
                                          (2, 4, 0), (2, 4, 1), (3, 4, 4), (3, 4, 5), (4, 4, 0), (4, 4, None)]),
    "Shitposter's Hornpipe": ("AB", 4, 160, [(0, 4, None), (0, 4, 0), (0, 4, None), (0, 4, 0), (1, 4, None), (1, 4, None)]),
    "Solventless Hop": ("AB", 4, 160, [(0, 4, None), (0, 4, 0), (1, 4, None), (1, 6, None)]),
}


@pytest.mark.parametrize("name", FORMS)
def test_a_tune_is_told_as_it_is_written(name):
    filename = name.lower().replace(" ", "-").replace("'", "")
    t, file = ask("tune", ask("preset", name)), json.loads((ROOT / "tunes" / f"{filename}.json").read_text())
    letters, metre, tempo, phrases = FORMS[name]
    assert ("".join(p["name"] for p in t["parts"]), t["metre"], t["tempo"]) == (letters, metre, tempo)
    assert [(p["part"], p["bars"], p["repeats"]) for p in t["phrases"]] == phrases
    passes = 2 if file["in_two"] and sum(file["parts"]) % 2 else 1
    assert (t["name"], t["key"], t["swing"], [p["bars"] for p in t["parts"]]) == (name, file["key"], file["swing"], file["parts"] * passes)
    assert t["credit"]["text"] == file["credit"] and t["credit"]["terms"] == file.get("terms")
    for some in (t["parts"], t["phrases"]):  # one after another, without a gap, from the beginning to the end
        for at, by in (("bar", "bars"), ("beat", "beats"), ("start", "duration")):
            assert [p[at] for p in some] == pytest.approx([sum(q[by] for q in some[:i]) for i in range(len(some))], abs=1e-5)
            assert sum(p[by] for p in some) == pytest.approx(t[by], abs=1e-5)
        assert all(p["beats"] == metre * p["bars"] and p["duration"] == pytest.approx(60 * p["beats"] / tempo, abs=1e-6) for p in some)
    assert [j for p in t["parts"] for j in p["phrases"]] == list(range(len(phrases)))
    assert all(t["phrases"][j]["part"] == i for i, p in enumerate(t["parts"]) for j in p["phrases"])
    for p in t["phrases"]:  # it lands on a note that sounds in its last bar
        lands = next(n for n in t["notes"] if n["beat"] == p["arrival"])
        assert p["beat"] <= p["arrival"] < p["beat"] + p["beats"] < p["arrival"] + lands["beats"] + metre
    written = re.findall(r"[A-G][b#]?m?7?(?:/[A-G][b#]?)?", " ".join(file["chart"]))
    assert [c["name"].replace("♯", "#").replace("♭", "b") for c in t["chords"]] == written * passes
    assert sum(c["beats"] for c in t["chords"]) == t["beats"]
    assert all(c["pitches"][0] == material.named(w.split("/")[0])[0] for c, w in zip(t["chords"], written * passes))
    assert len(t["notes"]) == (len(file["melody"]) + len(file["pickup"])) * passes


def test_landos_wager_leaves_half_a_bar_at_each_arrival_and_rejoins_two_earlier_phrases():
    s = ask("preset", "Lando's Wager")
    t = ask("tune", s)
    assert s["layers"]["melody"]["voice"] == "Fiddle"
    assert t["in_two"] and t["swing"] == 0 and t["key"] == "B" and t["scale"] == "minor"
    assert len(t["notes"]) == 82 and len(t["chords"]) == 19
    assert [(c["beat"], c["name"]) for c in t["chords"] if 40 <= c["beat"] <= 48] == [(40, "C♯"), (44, "F♯"), (48, "Bm")]

    def pair(start):
        return [(n["beat"] - start, n["beats"], n["midi"]) for n in t["notes"] if start <= n["beat"] < start + 8]

    assert pair(48) == pair(0) and pair(56) == pair(24)
    # The low B on the guitar puts the entire tune up one octave on the fiddle.
    written = tunes.TUNES["Lando's Wager"].melody.notes
    assert [(n["beat"], n["beats"], n["midi"]) for n in t["notes"]] == [(n.t, n.dur, n.midi + 12) for n in written]
    assert [pair(b)[-1] for b in (8, 24, 40, 56)] == [(4, 2, 73), (4, 2, 59), (4, 2, 85), (4, 2, 59)]


def test_golden_land_keeps_the_odd_bar_and_pickup_across_the_two_passes():
    s = ask("preset", "Golden Land o' Dreams")
    t = ask("tune", s)
    assert s["layers"]["melody"]["voice"] == "Fiddle"
    assert t["in_two"] and t["swing"] == .75 and t["key"] == "C" and t["scale"] == "major"
    assert len(t["notes"]) == 346 and len(t["chords"]) == 60
    for offset in (0, 156):
        assert [(p["name"], p["bars"]) for p in t["parts"] if offset <= p["beat"] < offset + 156] == [("A", 12), ("B", 13), ("C", 14)]
        notes = {n["beat"] - offset: (n["midi"], n["beats"]) for n in t["notes"]}
        assert [notes[b] for b in (98, 100)] == [(78, 2), (76, 1)]  # top of the double stop into E minor
        assert [notes[b] for b in (148, 154.5, 155, 155.5)] == [(72, 6), (67, .5), (69, .5), (71, .5)]
    # The last phrase of B ends halfway through a backing bar. C starts on the very next beat.
    for i in (5, 6, 14, 15):
        phrase = ask("phrase", s, seed=1, index=i, fidelity=1)
        p = t["phrases"][i]
        assert (phrase["bars"], phrase["duration"]) == (p["bars"], p["duration"])
        assert [n["why"]["beat"] for n in phrase["events"]] == [n["beat"] for n in t["notes"] if p["beat"] <= n["beat"] < p["beat"] + p["beats"]]


def test_shitposters_hornpipe_keeps_the_barnburner_turnaround():
    s = ask("preset", "Shitposter's Hornpipe")
    t = ask("tune", s)
    assert t["in_two"] and t["swing"] == 0.6 and t["key"] == "G" and t["scale"] == "major"
    assert s["layers"]["melody"]["voice"] == "Fiddle"
    assert len(t["notes"]) == 140 and len(t["chords"]) == 28
    assert [(c["beat"], c["beats"], c["name"], c["bass"]) for c in t["chords"] if "bass" in c] == [
        (8, 2, "D/A", 9), (24, 2, "D/A", 9), (56, 2, "D/A", 9), (88, 4, "D/A", 9)]
    # B4's grace note leads into the third of B7. B8 already ends with the pickup.
    assert next(n for n in t["notes"] if n["beat"] == 76) == {"beat": 76, "beats": 2, "midi": 75, "how": "slide-in", "bend": 1}
    assert [(n["beat"], n["midi"]) for n in t["notes"][-5:]] == [(92, 67), (94, 62), (94.5, 64), (95, 67), (95.5, 69)]


def test_chatbot_psychosis_keeps_the_anticipations_and_both_bass_walks():
    s = ask("preset", "Chatbot Psychosis")
    t = ask("tune", s)
    assert t["in_two"] and t["swing"] == 0.75 and t["key"] == "E" and t["scale"] == "minor"
    assert len(t["notes"]) == 128 and len(t["chords"]) == 34
    assert [(n["beat"], n["beats"]) for n in t["notes"][6:8]] == [(3.5, 1), (4.5, 0.5)]
    assert [(c["beat"], c["beats"], c["name"], c["bass"]) for c in t["chords"] if "bass" in c] == [
        (61, 1, "B/G", 7), (93, 1, "B/G", 7)]
    transposed = ask("tune", {**s, "key": "G"})
    assert [c["bass"] for c in transposed["chords"] if "bass" in c] == [10, 10]
    assert material.inspect(t)["chords"] == t["chords"]


def test_a_tune_is_told_in_the_state_s_key_and_at_its_tempo():
    s = ask("preset", "Solventless Hop")
    as_it_is, s["key"], s["shape"]["tempo"] = ask("tune", s), "Bb", 0.0
    t = ask("tune", s)
    assert (t["key"], t["tempo"], t["duration"]) == ("Bb", 100, 43.2) and t["chords"][0]["name"] == "B♭"
    assert {n["midi"] - m["midi"] for n, m in zip(t["notes"], as_it_is["notes"])} == {-2}
    assert [{**p, "start": 0, "duration": 0} for p in t["phrases"]] == [{**p, "start": 0, "duration": 0} for p in as_it_is["phrases"]]


def test_a_state_that_plays_no_tune_has_none():
    assert {name for name in MOODS if ask("tune", ask("preset", name))} == {n for n in MOODS if n in tunes.TUNES or n in tunes.ARRANGED}
    assert all(ask("tune", ask("preset", name)) for name in (*tunes.TUNES, *tunes.ARRANGED))
    s = ask("preset", "Mode Collapse")
    s["harmony"]["loop"] = s["harmony"]["loop"][:4]
    assert ask("tune", s) is None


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
    (lambda s: ask("phrase", s), "needs a seed"),
    (lambda s: ask("phrase", s, seed=1, bars=4), "no option 'bars': there are seed, index, fidelity, density, parts, recordings"),
    (lambda s: ask("phrase", s, seed=1, index=-1), "index is a number from 0 to 999, not -1"),
    (lambda s: ask("phrase", s, seed=1, index=0.5), "index is a whole number"),
    (lambda s: ask("phrase", s, seed=1, fidelity=0.5), "fidelity is for a line that plays a tune"),
    (lambda s: ask("phrase", ask("preset", "Mode Collapse"), seed=1, density=2), "density is a number from 0 to 1, not 2"),
    (lambda s: ask("phrase", {**ask("preset", "Mode Collapse"), "melody": {"style": "Motif"}}, seed=1, density=0.5), "density is for a line that plays a tune"),
    (lambda s: ask("phrase", s, seed=1, parts="melody"), "parts is a list of names, not \"melody\""),
    (lambda s: ask("phrase", s, seed=1, parts=["melody", "fiddle"]), "no part \"fiddle\": there are melody, pad, bass, pulse, drums, texture"),
    (lambda s: ask("phrase", s, seed=1, recordings="no"), "recordings is true or false"),
])
def test_what_makes_no_sense_is_refused_in_words(call, words):
    with pytest.raises(compose.Invalid, match=None) as e:
        call(ask("preset", "Dawn"))
    assert words in str(e.value)


def test_the_readme_says_what_it_answers():
    said = (ROOT / "README.md").read_text(encoding="utf-8")
    as_js = lambda x: re.sub(r"\.0\b", "", re.sub(r'"(\w+)":', r"\1:", json.dumps(x, ensure_ascii=False)).replace("{", "{ ").replace("}", " }"))
    s = ask("preset", "Solventless Hop")
    step = ask("evolve", s, seed=6, target=at(0.8, 0.3), pull=1)
    for x in (ask("position", s), step["position"], step["changes"]):
        assert as_js(x) in said, as_js(x)
    assert f"the {len(MOODS)} presets" in said and f"the {len(compose.settings())} settings" in said

    tune = ask("tune", s)
    for x in (tune["metre"], tune["tempo"], [p["bars"] for p in tune["phrases"]], [p["repeats"] for p in tune["phrases"]], tune["phrases"][3]):
        assert f"// {as_js(x)}" in said, as_js(x)
    for some in (tune, tune["parts"][0], tune["phrases"][0], tune["chords"][0], tune["notes"][0]):
        assert all(f"`{k}`" in said or re.search(rf"[{{,] {k}[, ]", said) for k in some), list(some)

    p = ask("phrase", s, seed=1)
    options = [x for x in inspect.signature(compose.phrase).parameters if x != "state"]
    assert all(f"| `{x}` |" in said for x in options) and all(re.search(rf"^\|[^|]*`{k}`", said, re.M) for k in p), list(p)
    assert [ask("phrase", s, seed="crooked", index=i)["duration"] for i in range(4)] == [6, 6, 6, 9] and "// 6, 6, 6 and 9 seconds" in said

    # an invisible fiddler
    s = ask("preset", "Mode Collapse")
    one, other = ({**s, "melody": {**s["melody"], "pull": pull, "density": density}} for pull, density in ((1, 0.5), (0.4, 0.2)))
    for i in range(8):
        assert ask("phrase", one, seed="a", index=i)["events"] != ask("phrase", other, seed="a", index=i)["events"]
        a, b = (ask("evolve", x, seed=f"step {i}", target=at(0.5, 0.2), pull=1, locks=KEEP_THE_TUNE) for x in (one, other))
        assert a["changes"] == b["changes"] != [] and a["position"] == b["position"]
        one, other = a["state"], b["state"]

    # there and back
    s = ask("preset", "Mode Collapse")
    here = ask("position", s)
    way = [{k: here[k] + (to - here[k]) * i / 24 for k, to in at(0.6, 0.3).items()} for i in range(25)]
    end = walk(s, [{"seed": f"there and back {i}", "target": t, "pull": 1, "locks": KEEP_THE_TUNE} for i, t in enumerate(way + way[::-1])])[-1]
    off = sum((end["position"][k] - here[k]) ** 2 for k in here) ** 0.5
    assert f"states[50] is {off:.2f} from the start on the map, and {len(evolve.diff(s, end['state']))} of its settings" in said


# the answers written down

def answers() -> dict:
    """For every preset, a digest of a path from it, and one of some phrases: the same seeds must go on giving the same music."""
    digest = lambda x: hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()[:12]
    out, phrases = {}, {}
    for name in MOODS:
        aims = int(digest(name), 16) % 2  # one in two goes somewhere (by its name: a new preset changes nothing for the others)
        steps = [{"seed": f"{name} {k}", "size": k / 10, "changes": 1 + k % 3, **({"target": at(k / 10, 1 - k / 10), "pull": k / 10} if aims else {})}
                 for k in range(11)]
        answers = walk(ask("preset", name), steps)
        for response in answers:  # compare to the exact paths saved before melody edits were available
            assert response["state"]["melody"].pop("line") is None
            assert response["state"]["evolve"].pop("form") is True
            for k in ("melody", "mix", "arrivals", "linked", "attachment"):
                response["state"]["evolve"].pop(k)
        out[name] = digest(answers)
        varied = [{"fidelity": x / 4, "density": 1 - x / 4} for x in range(5)] if name in tunes.TUNES else [{}] * 3
        phrases[name] = digest([ask("phrase", ask("preset", name), seed=name, index=3 * k, parts=list(score.PARTS), recordings=k % 2 == 0, **how)
                                for k, how in enumerate(varied)])
    return {"evolve": out, "phrase": phrases}


def test_the_answers_are_the_ones_written_down():
    """If they are not, somebody's path no longer leads where it did. compose-1.js says so by its `version`."""
    assert answers() == json.loads(KEPT.read_text())


if __name__ == "__main__":
    KEPT.write_text(json.dumps(answers(), indent=1) + "\n")
