"""Performances to compare, for other pages and programs (ambient/perform.py)."""

import collections
import copy
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402

from ambient import breaks, calls, perform as performing, samples, score, tunes  # noqa: E402
from ambient.perform import compare, perform, trace, vary  # noqa: E402
from ambient.samples import RING_S  # noqa: E402
from ambient.score import VOICES  # noqa: E402
from ambient.sounds import LAYERS  # noqa: E402
from ambient.state import MOODS, Invalid  # noqa: E402
from turns import a_few, turn  # noqa: E402

# the tunes as they were written, and one of them in every genre
TUNES = [name for name, s in MOODS.items() if (t := tunes.playing(s)) and s["melody"]["style"] == "Tune" and (not t.genre or t.of == "Mode Collapse")]
KNOWN = {v["name"]: v for v in VOICES.values()}
SOLVENTLESS = perform(MOODS["Solventless Hop"], seed=42)


def named(items):
    return {x["id"]: x for x in items}


def but(p, *keys):
    return {k: v for k, v in p.items() if k not in keys}


def changed(one, other):
    """The names of the notes that are not the same in two performances."""
    a, b = named(one["notes"]), named(other["notes"])
    return {i for i in a.keys() | b.keys() if a.get(i) != b.get(i)}


def edited(p, *interventions, **options):
    return vary(p, interventions=list(interventions), **options)


def whole(p):
    """What is true of any performance: every name once, bars, phrases and chords without a gap, and notes that can be played."""
    c = p["composition"]
    n = len(c["beats"])
    for items in (c["beats"], *([x["id"] for x in y] for y in (p["notes"], p["events"], p["decisions"], p["gestures"], c["bars"], c["phrases"], c["chords"]))):
        assert not [i for i, times in collections.Counter(items).items() if times > 1]
    for kind in ("bars", "phrases", "chords"):
        at = 0
        for x in c[kind]:
            assert x["beat"] == pytest.approx(at) and x["beats"] > 0, (kind, x)
            at = x["beat"] + x["beats"]
        assert at == pytest.approx(n), kind
    assert sum(s["beats"] for s in c["seeds"]) == n and len(p["clock"]) == n + 1
    notes = named(p["notes"])
    for x in p["notes"]:
        assert 0 <= x["beat"] < n and x["beats"] > 0 and x["gain"] > 0, x
    for e in p["events"]:  # as web/notes.js takes them
        assert e["voice"] in KNOWN and e["note"] in notes and e["part"] == notes[e["note"]]["part"]
        hz, gain = ([x for _, x in y] if isinstance(y, list) else [y] for y in (e.get("frequency", 440), e["gain"]))
        assert 0 <= e["start"] and 0.01 <= e["duration"] <= 3600 and 16 <= min(hz) <= max(hz) <= 12000 and 1 <= e["seed"] <= 1e9 and 0 <= min(gain) and 0 < max(gain) <= 100
    for d in p["decisions"]:
        assert not [i for i in d["notes"] if i in d["gone"]]
    json.dumps(p, allow_nan=False)


# A performance

def test_the_same_call_has_the_same_performance():
    p = perform(MOODS["Solventless Hop"], seed=42)
    assert p == SOLVENTLESS == json.loads(json.dumps(p)) and p["provenance"]["composer"] == performing.version()
    assert p["provenance"]["id"] == performing.name_of({**p, "provenance": but(p["provenance"], "id")})
    assert perform(MOODS["Solventless Hop"], seed="42") == p != perform(MOODS["Solventless Hop"], seed=43)


@pytest.mark.parametrize("recordings", [True, False])
@a_few("which", range(4), 1)
def test_every_preset_is_played(which, recordings):
    for name in list(MOODS)[which::4]:
        p = perform(MOODS[name], seed=name, phrases=3, recordings=recordings)
        whole(p)
        assert len(p["composition"]["phrases"]) == 3 and {n["part"] for n in p["notes"]} == set(p["musicians"])
        assert p["voices"] == [v for v in KNOWN if "recording" in KNOWN[v] and v in {e["voice"] for e in p["events"]}] and (recordings or not p["voices"])


@a_few("name", TUNES, 4)
def test_at_fidelity_1_the_tune_is_played_as_written(name):
    p = perform(MOODS[name], seed=1, fidelity=1)
    c, line = p["composition"], [n for n in p["notes"] if n["part"] == "melody"]
    assert {n["id"]: (n["midi"], n["beat"], n["beats"], n["how"]) for n in line} == {n["id"]: (n["midi"], n["beat"], n["beats"], n["how"]) for n in c["melody"]}
    assert {n["by"] for n in line} == {"tune"} and c["credit"]["text"]
    t = tunes.playing(MOODS[name])
    assert len(c["beats"]) == t.melody.beats and [x["beats"] for x in c["phrases"]] == [b1 - b0 for b0, b1 in map(t.melody.span, range(len(t.melody.phrases())))]


def test_a_longer_performance_begins_with_the_shorter():
    for name in ("Cognitive Surrender", "Dawn", "Red Wing"):
        short, longer = (perform(MOODS[name], seed=3, phrases=n) for n in (2, 5))
        a, b, end = named(short["notes"]), named(longer["notes"]), len(short["composition"]["beats"])
        last = short["composition"]["metre"] * 2  # what leads on to the next phrase knows what comes
        assert all(n == b[i] for i, n in a.items() if n["beat"] + n["beats"] < end - last), name


def test_a_second_time_through_the_tune_has_names_of_its_own():
    p = perform(MOODS["Solventless Hop"], seed=1, phrases=6, parts=["melody"])
    c = p["composition"]
    assert c["beats"][71:74] == ["71", "0@2", "1@2"] and c["phrases"][4]["id"] == "phrase:0@2" and c["phrases"][5]["repeats"] == "phrase:0@2"
    assert {n["part"] for n in p["notes"]} == {"melody"}


def test_the_options():
    s = MOODS["Solventless Hop"]
    assert perform({**s, "melody": {**s["melody"], "pull": 0.4, "density": 0.2}}, seed=1)["notes"] == perform(s, seed=1, fidelity=0.4, density=0.2)["notes"]
    one, both = (perform(s, seed=1, parts=parts) for parts in (["bass"], ["melody", "bass"]))
    assert one["notes"] == [n for n in both["notes"] if n["part"] == "bass"]
    assert not perform(s, seed=1, recordings=False)["voices"]


# Its strings

@pytest.mark.parametrize("name", ["Cognitive Surrender", "Down Yonder", "Red Wing"])
def test_a_string_holds_one_note_at_a_time(name):
    p = perform(MOODS[name], seed=5)
    notes, open_strings = named(p["notes"]), samples.SAMPLES["dobro"].strings
    assert p["gestures"]
    for k in range(1, 7):
        its = [g for g in p["gestures"] if g["string"] == k]
        for g, after in zip(its, [*its[1:], None]):
            assert g["at"] <= g["notes"][-1]["at"] < g["until"] <= g["notes"][-1]["at"] + RING_S + 1e-6
            assert after is None or g["until"] <= after["at"] + 1e-6
            assert g["ended"] in ("rang out", "damped") or g["ended"] == after["id"]
    for g in p["gestures"]:
        for n in g["notes"]:
            assert notes[n["id"]]["midi"] == open_strings[g["string"] - 1] + n["fret"] and notes[n["id"]]["string"] == g["string"]
        assert g["notes"][0]["id"] == g["id"] and all(n["how"] in ("slide", "hammer", "pull") for n in g["notes"][1:])
    assert {n["id"] for g in p["gestures"] for n in g["notes"]} == {i for i, n in notes.items() if n["part"] == "melody"}


# Edits

def test_an_edit_of_a_note_changes_that_note():
    p, note = SOLVENTLESS, "melody:24"
    was = named(p["notes"])[note]
    for change in ({"midi": 62}, {"beats": 2}, {"beat": 24.5}, {"beat": "24.5"}, {"how": "slide-in", "bend": 1}, {"gain": 0.1}, {"midi": 62, "beats": 0.25, "gain": 0.1}):
        q = edited(p, {"change": note, **change})
        now = named(q["notes"])[note]
        assert changed(p, q) == {note} and all(now[k] == (24.5 if k == "beat" else x) for k, x in change.items())
        assert but(q, "notes", "events", "provenance") == but(p, "notes", "events", "provenance") and whole(q) is None
        assert edited(q, {"change": note, "midi": was["midi"], "beats": was["beats"], "beat": was["beat"], "how": was["how"], "gain": was["gain"]})["composition"] == p["composition"]
    assert changed(p, edited(p, {"omit": note})) == {note}
    q = edited(p, {"insert": {"part": "melody", "midi": 67, "beat": 24.25, "beats": 0.25}})
    assert changed(p, q) == {"melody:24.25:new"} and q["provenance"]["interventions"][0]["id"] == "melody:24.25:new"
    assert named(q["notes"])["melody:24.25:new"]["by"] == "asked"


def test_the_lowest_and_highest_of_a_chord_and_a_drum_can_be_edited_too():
    p = perform(MOODS["Jazz club"], seed=1, phrases=1)
    for part in ("pad", "bass", "drums"):
        note = next(n for n in p["notes"] if n["part"] == part)
        assert changed(p, edited(p, {"change": note["id"], "gain": 0.01})) == {note["id"]} == changed(p, edited(p, {"omit": note["id"]}))


def test_an_edit_of_a_chord_keeps_the_melody():
    p = SOLVENTLESS
    q = edited(p, {"change": "chord:32", "to": "Dm"})
    assert {n["part"] for i in changed(p, q) for n in (named(p["notes"]).get(i) or named(q["notes"])[i],)} == {"pad", "bass"}
    assert all(named(p["notes"]).get(i, named(q["notes"]).get(i))["chord"] == "chord:32" for i in changed(p, q))
    assert [x["name"] for x in q["composition"]["chords"] if x["id"] == "chord:32"] == ["Dm"]
    assert edited(q, {"change": "chord:32", "to": next(x["name"] for x in p["composition"]["chords"] if x["id"] == "chord:32")})["notes"] == p["notes"]
    sooner = edited(p, {"change": "chord:32", "beat": 31})
    both = {**named(p["notes"]), **named(sooner["notes"])}
    assert named(sooner["composition"]["chords"])["chord:32"]["beat"] == 31 and {int(both[i]["beat"]) for i in changed(p, sooner)} == {31}


def test_the_form_can_be_edited():
    p = perform(MOODS["Solventless Hop"], seed=2, fidelity=1)
    line = lambda p: [(n["id"], n["beat"]) for n in p["notes"] if n["part"] == "melody"]
    beats = lambda p: p["composition"]["beats"]
    less = edited(p, {"omit": "bar:16"})
    assert beats(less)[14:18] == ["14", "15", "20", "21"] and line(less) == [(i, b - 4 * (b >= 16)) for i, b in line(p) if not 16 <= b < 20]
    more = edited(p, {"repeat": "bar:16", "times": 2})
    assert beats(more)[16:29] == [f"{b}{t}" for t in ("", "@2", "@3") for b in (16, 17, 18, 19)] + ["20"]
    assert {n["id"]: n["repeats"] for n in more["notes"] if "repeats" in n and n["part"] == "melody"} == {f"{i}@{t}": i for i, b in line(p) if 16 <= b < 20 for t in (2, 3)}
    again = edited(more, {"repeat": "phrase:16"})  # a bar of it is there three times already
    assert len(beats(again)) == 80 + 24 and whole(again) is None
    held = edited(p, {"insert": {"beats": 2}, "at": 16})
    assert beats(held)[15:19] == ["15", "15+1", "15+2", "16"] and not [n for n in held["notes"] if 16 <= n["beat"] < 18 and "swell" not in n["sounds"]]
    ending = edited(p, {"change": "phrase:48", "to": "phrase:0"})
    assert len(beats(ending)) == 64 and ending["composition"]["phrases"][-1]["repeats"] == "phrase:0"
    for q in (less, more, held, ending):
        whole(q)


def test_the_same_edit_of_a_bar_moves_what_comes_after():
    found = compare(SOLVENTLESS, edited(SOLVENTLESS, {"omit": "bar:16"}))
    assert found["composition"]["beats"] == {"added": [], "gone": ["16", "17", "18", "19"]} and found["moved"] == [{"from": "20", "beats": -4, "seconds": -1.5}]
    assert not found["notes"]["added"] and not found["notes"]["changed"] and 5.9 < found["first"]["start"] <= 6  # a note may be slid into
    assert all(f"beat:{int(float(i.split(':')[1]))}" in why for i, why in found["notes"]["because"].items())


def test_a_note_that_comes_because_a_bar_before_it_is_gone_says_so():
    """Only the performance without the bar has the note, and only the other one has the bar's beats."""
    p = perform(MOODS["Mode Collapse, tango"], seed=1, phrases=2)
    found = compare(p, vary(p, interventions={"omit": "bar:12"}, propagate=True))
    assert "pad:19.75:0" in found["notes"]["added"] and found["notes"]["because"]["pad:19.75:0"] == ["beat:15"]
    assert all(found["notes"]["because"].values())


def test_an_edit_of_a_voice_keeps_the_line():
    p = SOLVENTLESS
    q = edited(p, {"change": "melody", "voice": "Fiddle"})
    a, b = named(p["notes"]), named(q["notes"])
    assert {b[i]["voice"] for i in changed(p, q)} == {"Fiddle"} and {i for i in a if a[i]["part"] == "melody"} == changed(p, q)
    assert {(b[i]["midi"] - a[i]["midi"]) % 12 for i in a} == {0} and q["musicians"]["melody"] == {"voice": "Fiddle"}
    strung = edited(p, {"change": "melody", "voice": "Dobro"})
    assert strung["gestures"] and all("string" in n for n in strung["notes"] if n["part"] == "melody")
    bass = edited(p, {"change": "bass", "voice": "Sub"})
    assert {named(bass["notes"])[i]["part"] for i in changed(p, bass)} == {"bass"}


# Decisions

@a_few("which", range(4), 1)
def test_every_kind_of_decision_can_come_out_otherwise(which):
    """Only its own notes are different; what is as it was stays so; and back again it is the same."""
    rng, met = random.Random(which), collections.Counter()
    for name in [*TUNES, "Bluegrass", "Techno", "Jazz club", "Song", "Deep", "Lo-fi"][which::4]:
        for k in turn(name, ({}, {"fidelity": 0.5, "density": 0.3}, {"fidelity": 0.6, "density": 0.8}), 2) if name in TUNES else ({},):
            p = perform(MOODS[name], seed=which, phrases=2, **k)
            a, kinds = named(p["notes"]), collections.defaultdict(list)
            for d in p["decisions"]:
                kinds[d["what"], d["outcome"] is not False].append(d)
            for ds in rng.sample(list(kinds.values()), min(6, len(kinds))):
                d = rng.choice(ds)
                if d["what"] in ("walking", "acid", "choice"):  # not told: thrown for again
                    q = edited(p, {"decide": d["id"], "seed": 7})
                    assert changed(p, edited(q, {"decide": d["id"], "seed": which})) == set()
                    continue
                assert changed(p, edited(p, {"decide": d["id"], "as": d["outcome"]})) == set() == changed(p, edited(p, {"decide": d["id"], "as": d["outcome"]}, propagate=True))
                others = {True: [False], False: [True]}.get(d["outcome"]) or [x for x in d.get("from", []) if x != d["outcome"]][:2] + [max(1, d["outcome"] - 3) for _ in range(d["what"] in ("density", "thin"))]
                for x in others:
                    try:
                        q = edited(p, {"decide": d["id"], "as": x})
                    except Invalid as e:
                        assert "cannot come out as" in str(e)
                        continue
                    met[d["what"]] += 1
                    b, both = named(q["notes"]), [y for z in (p, q) for y in z["decisions"]]
                    alone = {y["id"] for y in p["decisions"]} ^ {y["id"] for y in q["decisions"]}  # what comes up only with it, or only without
                    own = {i for y in both if y["id"] == d["id"] or y["id"] in alone for i in y["notes"] + y["gone"]}
                    own |= {i for y in both if y["id"].rpartition(":")[0] in own or y["what"] == "more" and d["what"] == "density" for i in y["notes"] + y["gone"]}
                    for i in changed(p, q) - own:
                        differs = {k for k in {**a.get(i, {}), **b.get(i, {})} if a.get(i, {}).get(k) != b.get(i, {}).get(k)}
                        in_the_bar = d["what"] == "free" and any(d["beat"] <= n[i]["beat"] < d["beat"] + 8 for n in (a, b) if i in n)
                        assert differs <= {"beats"} or in_the_bar, (name, d["id"], x, i, a.get(i), b.get(i))
                    if {y["id"] for y in p["decisions"] if y["outcome"] is not False} <= {y["id"] for y in q["decisions"]}:  # it took no other with it
                        assert changed(p, edited(q, {"decide": d["id"], "as": d["outcome"]})) == set(), (name, d["id"], x)
    assert sum(met.values()) > 9 and len(met) >= 4, met


def test_two_notes_that_sound_alike_are_no_difference():
    """Whatever they are called: two players are told apart when they part, and not before."""
    p = perform(MOODS["Solventless Hop"], seed=42, parts=["melody"])
    a, b = (copy.deepcopy(p) for _ in range(2))
    e, f = (next(e for e in x["events"] if e["start"] > 2 and e["duration"] > 0.3) for x in (a, b))
    f |= {"id": "melody:other", "seed": e["seed"] + 1}
    assert compare(a, b)["first"] is None and compare(a, b)["sound"] == []
    f["duration"] = round(e["duration"] + 0.5, 6)  # until one of them begins to fade
    first = compare(a, b)["first"]
    assert e["start"] + e["duration"] - 0.1 < first["start"] <= e["start"] + e["duration"] and first["events"] == [e["id"], "melody:other"]
    b["events"].append({**e, "id": "melody:twice"})  # and two at once are louder than one
    assert compare(a, b)["first"]["start"] == e["start"]
    v = {"Banjo": "Banjo (model)"}  # its plucks begin as noise, with chance in it
    f["duration"], _ = e["duration"], b["events"].pop()
    assert compare(a, b)["first"] is None and compare(a, b, voices=v)["first"]["start"] == e["start"]


def test_a_decision_says_what_it_did():
    p = SOLVENTLESS
    d = next(d for d in p["decisions"] if d["what"] == "ornament" and d["outcome"] == "slide-in")
    note = named(p["notes"])[d["notes"][0]]
    assert note["how"] == "slide-in" and note["by"] == "slide-in" and 0 < d["chance"] < 1 and "slide-in" in d["from"] and sum(d["odds"]) == pytest.approx(1, abs=0.001)
    q = edited(p, {"decide": d["id"], "as": False})
    assert changed(p, q) == {note["id"]} and named(q["decisions"])[d["id"]] == {**but(d, "from", "odds"), "outcome": False, "notes": [], "asked": True}
    assert compare(p, q)["notes"]["because"] == {note["id"]: [d["id"]]}


# Consequences

def test_the_players_answer_a_note():
    """What hangs on it is played otherwise, and all that does not is as it was."""
    met = 0
    for name in turn("a note", TUNES, 4):
        p = perform(MOODS[name], seed=4, fidelity=0.5)
        for note in p["composition"]["melody"][3::59]:
            x = {"change": note["id"], "midi": note["midi"] + 2}
            there = note["id"] in named(p["notes"])  # else it is changed in the tune, and they still leave it out
            alone, answered = edited(p, x) if there else p, edited(p, x, propagate=True)
            assert not there or named(answered["notes"])[note["id"]]["midi"] == note["midi"] + 2
            far = [i for i in changed(p, answered) if abs(named(p["notes"]).get(i, note)["beat"] - note["beat"]) > 40]
            met += len(changed(p, answered)) > len(changed(p, alone))
            assert not far and all(named(p["notes"]).get(i, note).get("part", "melody") == "melody" for i in changed(p, answered))
    assert met


def test_the_players_answer_a_chord():
    p = perform(MOODS["Bluegrass"], seed=1)  # a chart and no tune
    q = edited(p, {"change": "chord:8", "to": "E7"}, propagate=True)
    parts = {(named(p["notes"]).get(i) or named(q["notes"])[i])["part"] for i in changed(p, q)}
    assert "melody" in parts and "pad" in parts and {i for i in changed(p, q) if named(p["notes"]).get(i, {"beat": 8})["beat"] < 7} == set()
    p = perform(MOODS["Dawn"], seed=1, phrases=6)  # with no chart the players choose the next chord from this one
    q = edited(p, {"change": p["composition"]["chords"][2]["id"], "to": "B"}, propagate=True)
    a, b = ([x["name"] for x in y["composition"]["chords"]] for y in (p, q))
    assert a[:2] == b[:2] and a[2] != b[2] == "B" and [len({n["midi"] % 12 for n in y["notes"] if n["part"] == "pad" and n["chord"] == y["composition"]["chords"][2]["id"]}) for y in (p, q)] == [4, 3]
    assert [x["name"] for x in edited(p, {"change": p["composition"]["chords"][2]["id"], "to": "B"})["composition"]["chords"]] == [*a[:2], "B", *a[3:]]


def test_an_edit_by_hand_survives_what_the_players_answer_elsewhere():
    p = SOLVENTLESS
    q = edited(edited(p, {"change": "melody:4", "midi": 64}, {"omit": "melody:60"}), {"decide": "melody:32:free", "as": True}, propagate=True)
    b = named(q["notes"])
    assert b["melody:4"]["midi"] == 64 and "melody:60" not in b and "melody:32:free:0" in b
    assert len(changed(edited(p, {"decide": "melody:32:free", "as": True}, propagate=True), q)) == 2


@a_few("name", ["Solventless Hop", "Red Wing", "Dawn", "Song", "Bluegrass"], 2)
def test_a_branch_keeps_the_opening(name):
    p = perform(MOODS[name], seed=1)
    at = len(p["composition"]["beats"]) // 2
    q = edited(p, {"branch": at, "seed": 2})
    a, b = named(p["notes"]), named(q["notes"])
    early = {i: n for i, n in a.items() if n["beat"] < at}
    assert early == {i: n for i, n in b.items() if n["beat"] < at} and changed(p, q)
    assert q["composition"]["beats"] == p["composition"]["beats"] and q["composition"]["phrases"] == p["composition"]["phrases"]
    assert changed(p, edited(p, {"branch": at, "seed": 1})) == set() and changed(q, edited(p, {"branch": at, "seed": 3}))
    assert compare(p, q)["first"]["start"] >= p["clock"][at] - RING_S and all(d["seed"] == "2" for d in q["decisions"] if d["beat"] >= at)
    back = edited(q, {"branch": at, "seed": 1})  # the branch taken back
    assert changed(p, back) == set() and back["composition"] == p["composition"]


# One after another

def some(rng, p):
    """Any intervention."""
    c, n = p["composition"], len(p["composition"]["beats"])
    form = [x["id"] for k in ("bars", "phrases") for x in c[k]] + [f"beat:{rng.choice(c['beats'])}"]
    note, chord, part = rng.choice(p["notes"]), rng.choice(c["chords"]), rng.choice([x for x in p["musicians"] if x != "drums"])
    return rng.choice([
        lambda: {"omit": rng.choice(form)}, lambda: {"insert": rng.choice(form), "at": rng.randint(0, n)}, lambda: {"insert": {"beats": rng.randint(1, 3)}, "at": rng.randint(0, n)},
        lambda: {"repeat": rng.choice(form), "times": rng.randint(1, 2)}, lambda: {"change": rng.choice(form), "to": rng.choice(form)},
        *[lambda: {"change": note["id"], **rng.choice([{"midi": rng.randint(50, 76)}, {"beat": rng.randint(0, 4 * n - 1) / 4}, {"beats": rng.choice([0.25, 1, 3])}, {"how": rng.choice(["pick", "slide", "slide-in"])}, {"gain": 0.2}])}] * 2,
        lambda: {"omit": note["id"]}, lambda: {"insert": {"part": "melody", "midi": rng.randint(50, 76), "beat": rng.randint(0, 4 * n - 1) / 4, "beats": 0.5}},
        lambda: {"change": chord["id"], "to": rng.choice(["Dm", "G7", "Bb", "E"])}, lambda: {"change": chord["id"], "beat": max(0, min(n - 1, chord["beat"] + rng.choice([-1, 1])))},
        lambda: {"omit": chord["id"]}, lambda: {"insert": {"chord": "F#m", "beat": rng.randint(0, n - 1), **rng.choice([{}, {"beats": 2}])}},
        lambda: {"decide": rng.choice(p["decisions"])["id"], "seed": rng.randint(1, 9)} if p["decisions"] else {"omit": note["id"]},
        lambda: {"branch": rng.randint(1, n - 1), "seed": rng.randint(1, 9)}, lambda: {"change": part, "voice": rng.choice([v for v in LAYERS[part] if v != "Off"])}])()


@a_few("which", range(4), 1)
def test_every_chain_of_interventions_holds_together(which):
    """Whatever is done after whatever else: a whole performance, the same if it is done at once, and none of it unexplained."""
    done = collections.Counter()
    for i, name in enumerate((list(MOODS)[which::4] + TUNES)[:14]):
        rng = random.Random(f"{which} {i}")
        p = first = perform(MOODS[name], seed=i, phrases=rng.randint(1, 3), **(rng.choice([{}, {"fidelity": 0.5}, {"fidelity": 0.7, "density": 0.3}]) if name in TUNES else {}))
        for _ in range(3):
            x = some(rng, p)
            try:
                q = vary(json.loads(json.dumps(p)), interventions=x, propagate=rng.random() < 0.5)
            except Invalid as e:
                assert len(str(e)) > 20
                continue
            whole(q)
            assert q["provenance"]["parent"] == p["provenance"]["id"] and len(q["provenance"]["interventions"]) == len(p["provenance"]["interventions"]) + 1
            why = compare(p, q)["notes"]["because"]
            assert set(why) >= {i for i in changed(p, q) if i not in named(p["notes"]) or i not in named(q["notes"])}
            done[next(iter(x))] += 1
            done["unexplained"] += sum(not w for w in why.values())
            done["notes"] += len(why)
            p = q
        at_once = vary(first, interventions=p["provenance"]["interventions"])
        assert but(at_once, "provenance") == but(p, "provenance"), (name, p["provenance"]["interventions"])
    assert len(done) >= 6 and done["unexplained"] < 0.01 * done["notes"], done


@pytest.mark.parametrize("name", ["Jazz club", "Funk"])
def test_without_the_first_beat(name):
    """And with it goes the throw for how the chords are struck in that bar: it is made with the first of them that is left."""
    p = perform(MOODS[name], seed=1, phrases=2)
    q = vary(p, interventions={"omit": "beat:0"}, propagate=True)
    assert len(q["clock"]) == len(p["clock"]) - 1 and {n["part"] for n in q["notes"]} == {n["part"] for n in p["notes"]}


def test_nothing_that_is_given_is_changed():
    p, state = copy.deepcopy(SOLVENTLESS), copy.deepcopy(MOODS["Solventless Hop"])
    perform(state, seed=1, fidelity=0.2)
    for x in ({"omit": "bar:16"}, {"change": "chord:32", "to": "Dm"}, {"branch": 40, "seed": 2}, {"change": "melody", "voice": "Dobro"}):
        for propagate in (False, True):
            edited(p, x, propagate=propagate)
    assert p == SOLVENTLESS and state == MOODS["Solventless Hop"]


def test_by_another_version_of_the_composer_only_what_was_played_can_be_edited():
    p = copy.deepcopy(SOLVENTLESS)
    p["provenance"]["composer"] = "0123456789ab"
    q = edited(p, {"change": "melody:4", "midi": 64}, {"omit": "bar:16"}, {"change": "melody", "voice": "Fiddle"})
    assert q["provenance"]["composer"] == "0123456789ab" and named(q["notes"])["melody:4"]["midi"] % 12 == 4
    for x in ({"change": "chord:32", "to": "Dm"}, {"decide": "melody:4:ornament", "as": True}, {"branch": 8, "seed": 1}, {"change": "melody:4", "midi": 64, "propagate": True}):
        with pytest.raises(Invalid, match="another version of the composer, 0123456789ab"):
            edited(p, x)


# What is different, and why

def test_two_that_are_the_same():
    found = compare(SOLVENTLESS, edited(SOLVENTLESS))
    assert found["same"] and found["first"] is None and found["sound"] == [] == found["moved"] and not any(found["notes"].values())


def test_only_the_notes_that_differ_can_be_heard():
    p = SOLVENTLESS
    q = edited(p, {"change": "melody:24", "midi": 62}, {"decide": "melody:38:slide", "as": False} if "melody:38:slide" in named(p["decisions"]) else {"omit": "bass:48"})
    found = compare(p, q)
    a, b = named(p["events"]), named(q["events"])
    differ = [e for i in a.keys() | b.keys() if a.get(i) != b.get(i) for e in (a.get(i), b.get(i)) if e]
    assert not found["same"] and found["first"]["start"] == min(e["start"] for e in differ)
    assert all(any(t0 <= e["start"] and e["start"] + e["duration"] <= t1 + 1e-6 for t0, t1 in found["sound"]) for e in differ)
    assert sum(t1 - t0 for t0, t1 in found["sound"]) <= sum(e["duration"] for e in differ) + 1e-6


def test_everything_about_one_thing():
    p = SOLVENTLESS
    d = next(d for d in p["decisions"] if d["outcome"] == "slide-in")
    note = d["notes"][0]
    q = edited(p, {"change": note, "midi": 62})
    about = trace(q, note)
    assert about["composition"]["written"]["id"] == note == about["performance"]["id"] and d["id"] in {x["id"] for x in about["interpretation"]}
    assert {e["id"] for e in about["rendering"]} == {note, f"{note}:grace"} and about["provenance"] == q["provenance"]["interventions"]
    assert trace(q, d["id"])["decision"]["outcome"] == "slide-in" and trace(q, "chord:32")["composition"]["id"] == "chord:32"
    assert [n["id"] for n in trace(q, "bar:16")["performance"]] == [n["id"] for n in q["notes"] if 16 <= n["beat"] < 20]
    layers = trace(q)
    assert list(layers) == ["composition", "interpretation", "performance", "gestures", "rendering", "provenance"] and layers["rendering"]["events"] == q["events"]
    assert trace(perform(MOODS["Cognitive Surrender"], seed=1), "melody:4")["gestures"]


# What makes no sense is refused in words

@pytest.mark.parametrize("x, words", [
    ("melody:4", "an intervention is an object"), ({}, "has one of change, omit"), ({"omit": "melody:4", "change": "melody:4"}, "has change and omit"),
    ({"change": "melody:4.1", "midi": 64}, "no note melody:4.1 in this performance: near it are"), ({"change": "melody:4"}, "takes midi or beat"),
    ({"change": "melody:4", "midi": 64.5}, "whole number"), ({"change": "melody:4", "midi": 40}, "midi on the Banjo is a number from 50 to 81, not 40"), ({"change": "melody:4", "pitch": 64}, "not pitch"), ({"change": "melody:4", "how": "bow"}, "how is one of"),
    ({"change": "melody:4", "how": "pick", "bend": 1}, "a bend is for"), ({"change": "melody:4", "beat": 900}, "beat is a number from 0 to 72"), ({"change": "melody:4", "beat": "90"}, "there is no beat 90"),
    ({"change": "chord:4", "to": "H"}, "there is no chord 'H'"), ({"change": "chord:5", "to": "D"}, "there is no chord:5"), ({"omit": "chord:0"}, "is the first chord"),
    ({"change": "chord:4", "beat": 9}, "can begin after beat 0 and before beat 6"), ({"omit": "bar:3"}, "there is no bar:3"), ({"change": "bar:4", "to": "melody:4"}, "can be changed to a beat, a bar or a phrase"),
    ({"insert": "bar:4"}, "takes at"), ({"insert": "bar:4", "at": 4.5}, "a whole beat"), ({"insert": {"beats": 0}, "at": 4}, "beats is a number from 1 to 64"), ({"insert": {"part": "melody", "beat": 4}}, "needs its midi"),
    ({"insert": {"part": "kazoo", "beat": 4, "midi": 60}}, "a note goes into one of the parts"), ({"insert": {"beat": 4, "midi": 60}}, "to insert takes a note"), ({"repeat": "melody:4"}, "can be repeated"),
    ({"repeat": "bar:4", "times": 65}, "times is a number from 1 to 64"), ({"decide": "melody:4:ornament"}, "either as"), ({"decide": "melody:4:kazoo", "as": True}, "no decision melody:4:kazoo in this performance"),
    ({"decide": "melody:5:ornament", "as": "kazoo"}, "cannot come out as \"kazoo\" here: it can be"), ({"branch": 4}, "takes seed"), ({"branch": 72, "seed": 1}, "before the performance's end"),
    ({"change": "melody", "voice": "Kazoo"}, "no voice \"Kazoo\""), ({"change": "drums", "voice": "Kit"}, "there is no drums in this performance"), ({"change": "bass:4", "how": "slide"}, "not how"),
    ({"omit": "bar:4", "propagate": 1}, "propagate is true or false")])
def test_what_makes_no_sense_is_refused(x, words):
    with pytest.raises(Invalid) as e:
        vary(perform(MOODS["Solventless Hop"], seed=42, parts=["melody", "pad", "bass"]), interventions=x)
    assert words in str(e.value)


def test_calls_that_make_no_sense_are_refused():
    s = MOODS["Dawn"]
    for call, words in ((lambda: perform(s, seed=1, phrases=0), "phrases is a number from 1 to 100"), (lambda: perform(s, seed=1, fidelity=1), "for a line that plays a tune"),
                        (lambda: perform(None, seed=1), "a state is an object"), (lambda: perform(s, seed=None), "a number or a string"), (lambda: perform(s, seed=1, parts=["kazoo"]), "no part"),
                        (lambda: vary(s, interventions=[]), "a performance is an object"), (lambda: compare(SOLVENTLESS, None), "a performance is an object"),
                        (lambda: trace(SOLVENTLESS, "melody:1000"), "there is no melody:1000"), (lambda: vary(SOLVENTLESS, interventions={"repeat": "phrase:0", "times": 64}, propagate=True) and vary(
                            perform(MOODS["Solventless Hop"], seed=1, phrases=4, parts=["bass"]), interventions=[{"insert": {"beats": 64}, "at": 0}, {"repeat": "phrase:48", "times": 64}, {"repeat": "phrase:48", "times": 64}, {"repeat": "phrase:48", "times": 64}]), "at most 4096 beats")):
        with pytest.raises(Invalid) as e:
            call()
        assert words in str(e.value)


def test_what_performances_md_says():
    p = SOLVENTLESS
    assert (len(p["notes"]), p["duration"], p["clock"][32]) == (339, 27, 12)
    found = compare(p, edited(p, {"decide": "melody:6.5:ornament", "as": False}))
    assert found["notes"]["changed"] == [{"id": "melody:6.5", "how": ["slide-in", "pick"], "bend": [1, None], "by": ["slide-in", "tune"]}]
    assert found["notes"]["because"] == {"melody:6.5": ["melody:6.5:ornament"]} and found["sound"] == [[2.415, 2.487]]
    assert compare(p, edited(p, {"branch": 32, "seed": 7}))["first"] == {"start": 13.35, "events": ["melody:35.5"]}
    assert compare(p, edited(p, {"omit": "bar:16"}))["moved"] == [{"from": "20", "beats": -4, "seconds": -1.5}]
    assert compare(p, edited(p, {"change": "melody:24", "midi": 62}))["notes"]["changed"] == [{"id": "melody:24", "midi": [60, 62], "frequency": [261.625565, 294.328761]}]
    grass = perform(MOODS["Bluegrass"], seed=1)
    parts = lambda q: {x["id"].partition(":")[0] for x in compare(grass, q)["notes"]["changed"]}
    assert parts(edited(grass, {"change": "chord:8", "to": "E7"})) == {"pad", "bass", "pulse"} and parts(edited(grass, {"change": "chord:8", "to": "E7"}, propagate=True)) == {"melody", "pad", "bass", "pulse"}


@a_few("name", TUNES, 4)
def test_a_phrase_can_land_elsewhere_or_be_led_to_otherwise(name):
    p = perform(MOODS[name], seed=6)
    notes = named(p["notes"])
    voice = MOODS[name]["layers"]["melody"]["voice"]
    low = breaks.IDIOMS.get(voice, breaks.ANY).lo
    assert all(phrase["arrival"] in notes for phrase in p["composition"]["phrases"])
    for phrase in p["composition"]["phrases"][1:3]:
        for note in [phrase["arrival"], *phrase["approach"]]:
            if note in notes:
                pitch = notes[note]["midi"]
                q = edited(p, {"change": note, "midi": pitch + (1 if pitch == low else -1)})
                assert changed(p, q) == {note} and q["composition"] == p["composition"]


def test_as_a_page_asks():
    app = calls.App()
    p = json.loads(app.answer(json.dumps(["perform", [MOODS["Solventless Hop"]], {"seed": 42}])))["answer"]
    assert p == SOLVENTLESS
    q = json.loads(app.answer(json.dumps(["vary", [p], {"interventions": {"omit": "melody:4"}}])))["answer"]
    assert json.loads(app.answer(json.dumps(["compare", [p, q], {}])))["answer"]["notes"]["gone"] == ["melody:4"]
    assert "needs a seed" in json.loads(app.answer(json.dumps(["perform", [MOODS["Dawn"]], {}])))["error"]


assert score.PARTS
