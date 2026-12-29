"""How the melody is played by hand in performances (ambient/articulation.py)."""

import json
import math
import random
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest  # noqa: E402
from test_material import BAND, SLIDES  # noqa: E402
from test_perform import TUNES, but, edited, named, some, whole  # noqa: E402

from ambient import curves  # noqa: E402
from ambient.perform import compare, perform, trace, vary  # noqa: E402
from ambient.state import MOODS, Invalid, merge  # noqa: E402
from ambient.strings import OPEN  # noqa: E402
from turns import a_few  # noqa: E402

DOBRO = OPEN["Dobro"]


LINE = "a line on a dobro"  # made up over a tune's chords, with many slides, each of them with time to arrive


def played(articulation, name=None, voice=None, **options):
    """A preset, or such a line; or the band with a tune that has slides and more of the kind."""
    state = merge(MOODS["Red Wing"], {"melody": {"style": "Phrases"}}) if name == LINE else MOODS[name] if name else BAND
    state = merge(state, {"layers": {"melody": {"voice": voice}}}) if voice else state
    return perform(state, **{"seed": 7 if name == LINE else 1, "articulation": articulation, **({} if name else {"tune": SLIDES}), **options})


def cents(a, b):
    return 1200 * math.log2(a / b)


def heard(p, gesture, at):
    """What sounds of a gesture at a time of the performance: hertz, gain, brightness."""
    e = named(p["events"])[gesture["id"]]
    return curves.note_at(e, at - e["start"])


def slides(p, *how):
    """[gesture, note before, note] for each that is slid to, or played in another way from the one before it."""
    notes = named(p["notes"])
    return [(g, notes[a["id"]], notes[b["id"]]) for g in p["gestures"] for a, b in zip(g["notes"], g["notes"][1:]) if b["how"] in (how or ("slide",))]


def by_hand(p):
    """What is true of any performance whose melody is played in strokes."""
    whole(p)
    notes, events, picks = named(p["notes"]), named(p["events"]), {}
    for g in p["gestures"]:
        e, lasts = events[g["id"]], g["until"] - g["at"]
        assert e["start"] == g["at"] and lasts > 0 and e.get("notes", [e["note"]]) == [n["id"] for n in g["notes"]] and len(curves.values(e)) <= curves.MOST + 4
        for k in ("frequency", "gain", "brightness"):
            if isinstance(e[k], list):
                at = [t for t, _ in e[k]]
                assert at[0] == 0 and at == sorted(at) and at[-1] <= lasts + 2e-6
        assert all(0 <= v["from"] < v.get("until", lasts + 1e-6) <= lasts + 2e-6 for v in e.get("vibrato", ()))
        assert g["ended"] in ("rang out", "damped", "over") or g["ended"] == e["cut"] and (not g["damp"] or curves.note_at(e, lasts)["gain"] < 1e-3)
        for n in g["notes"]:
            assert (notes[n["id"]].get("string"), notes[n["id"]].get("fret")) == (g.get("string"), n.get("fret"))
        if g["by"] == "pick" and "string" in g:
            before = picks.get(g["string"])
            assert before is None or before["until"] <= max(g["at"], before["at"] + 0.002) + 2e-6
            picks[g["string"]] = g
    melody = {i for i, n in notes.items() if n["part"] == "melody" and "missed" not in n}
    assert not p["gestures"] or {n["id"] for g in p["gestures"] for n in g["notes"]} == melody


# All of it

@pytest.mark.parametrize("name, voice", [(None, None), ("Solventless Hop", None), ("Mode Collapse", None), ("Red Wing", None), ("Cedar Point Reel", "Mandolin"), ("Dawn", "Dobro"), ("Dawn", "Flute")])
def test_the_notes_are_the_same_however_they_are_played(name, voice):
    spec = {"vibrato": {"depth": [0.1, 0.3], "least": 0.2}, "slide": {"leaves": -0.1}, "slideIn": {"arrives": [0.02, 0.1]}, "hammer": 0.2, "off": 5, "damp": 0.02}
    for timing in (None, {"tempo": 80, "musicians": {"melody": {"behind": 0.03, "jitter": 0.01, "hesitate": 0.1, "miss": 0.1}}}):
        plain, p = (played(x, name, voice, phrases=3, timing=timing) for x in (None, spec))
        by_hand(p)
        assert p["gestures"] and p["composition"] == plain["composition"] and p["decisions"] == plain["decisions"]
        assert [but(n, "string", "fret", "articulation") for n in p["notes"]] == [but(n, "string", "fret") for n in plain["notes"]]
        assert [e for e in p["events"] if e["part"] != "melody"] == [e for e in plain["events"] if e["part"] != "melody"]
        assert but(edited(plain, {"articulation": spec}), "provenance") == but(p, "provenance")  # and it makes no difference when it is asked for
        assert but(edited(p, {"articulation": None}), "provenance") == but(plain, "provenance")
        if voice != "Flute" and name != "Mode Collapse":
            assert all(n["string"] for n in p["notes"] if n["part"] == "melody")
    if name in (None, "Red Wing"):  # on the same strings
        assert [(n["string"], n["fret"]) for n in p["notes"] if n["part"] == "melody"] == [(n["string"], n["fret"]) for n in plain["notes"] if n["part"] == "melody"]


def test_what_is_struck_and_rings_is_not_played_by_hand():
    p, plain = (played(x, "Solventless Hop", "Marimba") for x in ({"vibrato": 1}, None))
    assert p["events"] == plain["events"] and not p["gestures"] and all("articulation" not in n for n in p["notes"])


def test_one_pick_is_one_single_note():
    p, plain = played({}), played(None)
    by_hand(p)
    notes = named(p["notes"])
    assert len([e for e in p["events"] if e["part"] == "melody"]) == len(p["gestures"]) < len([e for e in plain["events"] if e["part"] == "melody"])
    found = slides(p, "slide", "hammer", "pull")
    assert len(found) > 10 and {b["how"] for _, _, b in found} == {"slide", "hammer"}
    for g, a, b in (x for x in found if x[1]["how"] != "slide-in"):
        assert abs(cents(heard(p, g, a["start"] + 0.001)["frequency"], a["frequency"])) < 0.01 and abs(cents(heard(p, g, b["start"] + 0.011)["frequency"], b["frequency"])) < 0.01
    # what was slid to begins where its pick does not, and has its account all the same
    g, _, b = found[0]
    assert [e["id"] for e in trace(p, b["id"])["rendering"]] == [g["id"]] == [x["id"] for x in trace(p, b["id"])["gestures"]] and notes[g["id"]]["how"] != b["how"]


# Slides

@pytest.mark.parametrize("path, half", [("even", 0.5), ("smooth", 0.5), ("early", 0.875), ("late", 0.125), ([[0, 0], [0.25, 1.5], [0.5, 0.25], [1, 1]], 0.25)])
def test_a_slide_leaves_moves_and_arrives_as_asked(path, half):
    p = played({"slide": {"leaves": -0.08, "arrives": 0.05, "path": path}}, LINE)
    found = slides(p)
    assert len(found) > 10
    for g, a, b in found:
        leaves = max(b["start"] - 0.08, a["start"])
        at = lambda t: cents(heard(p, g, t)["frequency"], a["frequency"]) / 100
        far = cents(b["frequency"], a["frequency"]) / 100
        assert at(leaves) == pytest.approx(0, abs=1e-3) and at(b["start"] + 0.05) == pytest.approx(far, abs=1e-3)
        assert at((leaves + b["start"] + 0.05) / 2) == pytest.approx(half * far, abs=0.02)
        assert {"leaves": pytest.approx(leaves, abs=2e-6), "arrives": pytest.approx(b["start"] + 0.05, abs=2e-6), "path": path}.items() <= next(m for m in g["moves"] if abs(m["arrives"] - b["start"] - 0.05) < 1e-5).items()


def test_left_to_itself_the_hand_slides_at_its_speed():
    for speed in (12.5, 30):
        p = played({"slide": {"speed": speed}, "slideIn": {"speed": speed}}, LINE, timing={"tempo": 60})
        for g, a, b in slides(p):
            m = next(m for m in g["moves"] if abs(m["arrives"] - b["start"]) < 1e-5)  # it arrives as the note is to come
            assert m["arrives"] - m["leaves"] == pytest.approx(min(abs(m["to"] - m["from"]) / speed, (b["start"] - a["start"]) / 2), abs=1e-5)
        into = [(g, n) for g in p["gestures"] for n in p["notes"] if n["id"] == g["id"] and n["how"] == "slide-in" and n["fret"] > n["bend"]]
        assert len(into) > 3
        for g, n in into:
            m = g["moves"][0]
            assert g["place"] == pytest.approx(m["to"] - n["bend"], abs=1e-5) and m["leaves"] == n["start"] and m["arrives"] - m["leaves"] == pytest.approx(n["bend"] / speed, abs=1e-5)


def test_two_slides_with_the_same_ends_are_told_apart_only_between_them():
    p = played({}, LINE)
    g, a, b = next(x for x in slides(p) if x[2]["start"] - x[1]["start"] > 0.3)
    early, late = (edited(p, {"change": b["id"], "slide": {"leaves": -0.15, "path": path}}) for path in ("early", "late"))
    found = compare(early, late)
    assert [x["id"] for x in found["events"]["changed"]] == [g["id"]] and found["notes"]["because"] == {b["id"]: ["asked"]}
    assert found["first"] == {"start": pytest.approx(b["start"] - 0.15, abs=0.003), "events": [g["id"]]}
    other = compare(early, edited(early, {"change": b["id"], "slide": None}))["notes"]["changed"][0]["articulation"][1]
    assert other == {"slide": {"arrives": 0, "speed": 12.5, "path": "smooth"}}


def test_a_hammer_adds_a_pick_of_its_own_if_it_is_asked_to():
    p, q = played({}), played({"hammer": {"takes": 0.02, "adds": 0.25}})
    assert {g["by"] for g in p["gestures"]} == {"pick"}
    notes, events, added = named(q["notes"]), named(q["events"]), [g for g in q["gestures"] if g["by"] == "hammer"]
    line = [n for n in q["notes"] if n["part"] == "melody" and n["how"] != "double"]  # (at the end of the neck the note before is on another string: then it is picked)
    assert {g["id"] for g in added} == {n["id"] for a, n in zip(line, line[1:]) if n["how"] == "hammer" and n["string"] == a["string"]} and len(added) > 3
    for g in added:
        n, gain = notes[g["id"]], events[g["id"]]["gain"]
        assert g["at"] == n["start"] and (gain if isinstance(gain, (int, float)) else gain[0][1]) == pytest.approx(0.25 * n["gain"], abs=1e-5)
        assert heard(q, g, g["at"] + 0.02)["frequency"] == pytest.approx(n["frequency"], abs=1e-3) != heard(q, g, g["at"] + 0.005)["frequency"]


# What shakes it, and where it is

def test_where_each_string_is_picked():
    plain, p = played({"hammer": 0.3}), played({"hammer": 0.3, "pick": [0.1, 0.3]})
    by_hand(p)
    events, places = named(p["events"]), []
    for g in p["gestures"]:
        e, n = events[g["id"]], named(p["notes"])[g["notes"][0]["id"]]
        assert (e["string"], e["open"]) == (g["string"], g["open"]) and e.get("pick") == g["pick"]
        if g["by"] == "pick":
            assert g["pick"] == n["articulation"]["pick"] and 0.1 <= g["pick"] <= 0.3
            places.append(g["pick"])
        else:  # it is struck where it is stopped now, or plucked where it was stopped: at the higher of the two
            stopped = max(g["place"], *(m["from"] for m in g["moves"]), *(m["to"] for m in g["moves"]))
            assert g["pick"] == pytest.approx(min(0.99, 2 ** (-stopped / 12)), abs=2e-3)
    assert len(set(places)) > 20
    # nothing else is different, and without it only what is hammered on has a place of its own
    assert [but(e, "pick") for e in p["events"]] == [but(e, "pick") for e in plain["events"]]
    assert all(("pick" in g) == (g["by"] != "pick") for g in plain["gestures"])
    # only a voice that has strings lets it be heard
    assert compare(plain, p)["sound"] == [] and compare(plain, p, voices={"Dobro": "Dobro (string)"})["sound"]
    n = next(n for n in p["notes"] if n["part"] == "melody" and n["how"] == "pick")
    other = vary(p, interventions={"change": n["id"], "pick": 0.5})
    assert named(other["gestures"])[n["id"]]["pick"] == 0.5 and compare(p, other)["gestures"]["changed"] == [{"id": n["id"], "pick": [n["articulation"]["pick"], 0.5]}]
    assert vary(other, interventions={"change": n["id"], "pick": None})["notes"] == p["notes"]


def test_vibrato_is_for_long_notes_that_are_stopped():
    p = played({"vibrato": {"depth": [0.1, 0.5], "rate": 5, "from": 0.1, "over": 0.2, "least": 0.35}}, LINE)
    beat, notes = 60 / p["composition"]["tempo"], named(p["notes"])
    shaken = {v["note"]: (g, v) for g in p["gestures"] for v in g["vibrato"]}
    assert set(shaken) <= {n["id"] for n in notes.values() if n["part"] == "melody" and n["fret"] and n["beats"] * beat >= 0.35 - 1e-6}
    depths = [v["depth"] for _, v in shaken.values()]
    assert len(set(depths)) == len(depths) > 20 and min(depths) >= 0.1 and max(depths) <= 0.5 and 0.2 < statistics.mean(depths) < 0.4
    for i, (g, v) in shaken.items():
        n = notes[i]
        assert v["from"] == pytest.approx(n["start"] + 0.1) and v["until"] <= g["until"]
        after = next((m for m in g["moves"] if m["leaves"] > n["start"] + 1e-6), None)
        assert after is None or v["until"] <= after["leaves"]  # not while the hand is on its way to the next
        if v["until"] - v["from"] > 0.5:
            top = heard(p, g, n["start"] + 0.1 + 0.25)["frequency"]
            assert cents(top, n["frequency"]) == pytest.approx(100 * v["depth"], abs=1)


def test_how_far_off_the_hand_is():
    p = played({"off": 6})
    off = [cents(heard(p, g, g["at"])["frequency"], n["frequency"]) for g in p["gestures"] for n in p["notes"] if n["id"] == g["id"] and n["how"] == "pick"]
    fretted = [x for x in off if abs(x) > 0.01]
    assert 4 < statistics.pstdev(fretted) < 8 and max(map(abs, fretted)) <= 18.01 and len(off) - len(fretted) > 10  # (open strings are as they are tuned)
    assert all(n["frequency"] == m["frequency"] for n, m in zip(p["notes"], played({})["notes"]) if "frequency" in n)


def test_a_string_that_is_out_of_tune():
    flat = [x - (0.2 if i == 1 else 0) for i, x in enumerate(DOBRO)]
    p, q = played({}), played({"strings": flat})
    for g, h in zip(p["gestures"], q["gestures"]):
        assert cents(h["open"], g["open"]) == pytest.approx(-20 if g["string"] == 2 else 0, abs=0.01) and g["place"] == h["place"]
        assert cents(heard(q, h, h["at"] + 0.01)["frequency"], heard(p, g, g["at"] + 0.01)["frequency"]) == pytest.approx(-20 if g["string"] == 2 else 0, abs=0.01)
    found = compare(p, edited(p, {"articulation": {"strings": flat}}))
    assert not found["notes"]["changed"] and {x["id"] for x in found["events"]["changed"]} == {g["id"] for g in p["gestures"] if g["string"] == 2}
    # and tuned otherwise the notes are where they are then
    drop = played({"strings": [62, 57, 54, 50, 45, 38]})
    by_hand(drop)
    assert all(n["midi"] == (62, 57, 54, 50, 45, 38)[n["string"] - 1] + n["fret"] for n in drop["notes"] if n["part"] == "melody")
    retuned = compare(p, edited(p, {"articulation": {"strings": [62, 57, 54, 50, 45, 38]}}))["notes"]
    assert retuned["changed"] and {x for why in retuned["because"].values() for x in why} == {"articulation"}


# What ends it

def test_a_bar_is_at_one_fret():
    def together(p):
        """The frets of the stopped strings that sound at one moment, 0.05 s after each pick."""
        out = []
        for g in p["gestures"]:
            t = g["at"] + 0.05
            out.append({f for h in p["gestures"] if h["at"] <= t < h["until"] for f in [max((n for n in h["notes"] if n["at"] <= t), key=lambda n: n["at"])["fret"]] if f})
        return out

    line = "Cognitive Surrender"  # (it has no notes added to others)
    p = played({"damp": 0.03}, line)
    assert max(map(len, together(p))) == 1 and any(0 in [n["fret"] for n in g["notes"]] and g["until"] - g["at"] > 1 for g in p["gestures"])  # what is open rings on
    assert max(map(len, together(played({"reach": 24}, line)))) > 2
    guitar = played({}, line, "Acoustic guitar")
    assert 1 < max(map(len, together(guitar))) and all(max(f) - min(f) <= 4 for f in together(guitar) if f)
    rings = [g["until"] - g["at"] for g in played({"ring": 0.5, "reach": 24}, line)["gestures"] if g["ended"] == "rang out"]
    assert rings and max(rings) <= 0.5 + 1e-6


def test_the_banjos_short_string_is_only_played_open():
    p = played({}, "Solventless Hop", phrases=8)
    fifth = [n for n in p["notes"] if n["part"] == "melody" and n["string"] == 5]
    assert fifth and {n["fret"] for n in fifth} == {0}


# One note

def test_what_is_asked_of_one_note():
    p = played({"vibrato": 0.3})
    string = {n["id"]: n.get("string") for n in p["notes"]}  # one that ends because the hand goes elsewhere
    note = next(n for g in p["gestures"] for n in p["notes"] if n["id"] == g["id"] and n["how"] == "pick" and n["fret"] and "vibrato" in n.get("articulation", {})
                and g["until"] - g["at"] > 1 and len(g["notes"]) == 1 and string.get(g["ended"]) not in (None, n["string"]))
    i, at = note["id"], note["start"]

    def with_(**x):
        q = edited(p, {"change": i, **x})
        by_hand(q)
        assert {n["id"] for n in compare(p, q)["notes"]["changed"]} == {i}
        return q, next(g for g in q["gestures"] if g["id"] == i), named(q["notes"])[i]

    def db(q, g, t):
        return 20 * math.log10(heard(q, g, at + t)["gain"] / note["gain"])

    q, g, n = with_(level=[[0, -12], [0.3, 0], [0.6, 6]])
    assert [db(q, g, t) for t in (0, 0.15, 0.3, 0.45, 0.6, 0.8)] == pytest.approx([-12, -6, 0, 3, 6, 6], abs=0.05) and n["articulation"]["asked"] == ["level"]
    q, g, _ = with_(brightness=[[0, 0.2], [0.5, 0.8]])
    assert heard(q, g, at + 0.25)["brightness"] == pytest.approx(0.5)
    assert with_(brightness=0.9)[0]["events"] != p["events"]  # (a recording takes no notice of a brightness that never changes)
    q, g, _ = with_(off=[[0, 0], [0.2, 0], [0.4, -50], [0.4, 25], [0.6, 5]], vibrato=0)
    assert [cents(heard(q, g, at + t)["frequency"], note["frequency"]) for t in (0.1, 0.3, 0.399, 0.5, 0.8)] == pytest.approx([0, -25, -49.75, 15, 5], abs=0.2) and not g["vibrato"]
    q, g, _ = with_(rings=0.3, damp=0.1)
    assert (g["ended"], g["damp"], g["until"]) == ("damped", 0.1, pytest.approx(at + 0.4)) and [heard(q, g, at + t)["gain"] / note["gain"] for t in (0.3, 0.35, 0.4)] == pytest.approx([1, 0.5, 0], abs=1e-3)
    q, g, _ = with_(rings=5)  # though the hand goes elsewhere
    assert g["until"] > next(g for g in p["gestures"] if g["id"] == i)["until"]
    q, g, _ = with_(again=[0.25, 0.5])
    more = [h for h in q["gestures"] if h["notes"][0]["id"] == i]
    assert [h["id"] for h in more] == [i, f"{i}:again", f"{i}:again:2"] and [h["at"] - at for h in more] == pytest.approx([0, 0.25, 0.5], abs=1e-5)
    assert [h["ended"] for h in more[:2]] == [h["id"] for h in more[1:]] and len({json.dumps(e["seed"]) for e in q["events"] if e["note"] == i}) == 3
    assert not with_(vibrato=0)[1]["vibrato"] and with_(vibrato={"depth": 0.5, "from": 0})[1]["vibrato"][0]["depth"] == 0.5
    # what is asked of it stays, whatever is asked for in all; and null takes it back
    other = edited(p, {"change": i, "vibrato": 0.7}, {"articulation": {"vibrato": 0.1}})
    assert named(other["notes"])[i]["articulation"]["vibrato"]["depth"] == 0.7 and {n["articulation"]["vibrato"]["depth"] for n in other["notes"] if "vibrato" in n.get("articulation", ())} == {0.1, 0.7}
    assert named(edited(other, {"change": i, "vibrato": None})["notes"])[i]["articulation"]["vibrato"]["depth"] == 0.1


def test_a_note_on_another_string():
    for p in (played({}), played(None)):
        n = next(n for n in p["notes"] if n.get("string") == 1 and n["fret"] in (3, 4, 5) and n["how"] == "pick")
        q = edited(p, {"change": n["id"], "string": 2})
        g = next(g for g in q["gestures"] if g["id"] == n["id"])
        assert (g["string"], g["notes"][0]["fret"]) == (2, n["fret"] + 3) == (named(q["notes"])[n["id"]]["string"], named(q["notes"])[n["id"]]["fret"])
        assert compare(p, q)["notes"]["changed"] == [{"id": n["id"], "string": [1, 2], "fret": [n["fret"], n["fret"] + 3]}] and compare(p, q)["notes"]["because"] == {n["id"]: ["asked"]}
        assert named(edited(q, {"change": n["id"], "string": None})["notes"])[n["id"]]["string"] == 1
    q = edited(played({}), {"insert": {"part": "melody", "midi": 67, "beat": 2.75, "beats": 0.25, "string": 3, "vibrato": 0.5, "how": "slide-in"}})
    n = named(q["notes"])["melody:2.75:new"]
    assert (n["string"], n["fret"], n["articulation"]["asked"], n["articulation"]["slide"]["speed"]) == (3, 12, ["vibrato"], 12.5)


def test_another_way_to_play_a_note():
    p = played({}, LINE)
    g, a, b = slides(p)[0]
    q = edited(p, {"change": b["id"], "slide": {"path": "late"}}, {"change": b["id"], "how": "pick"})
    assert "articulation" not in named(q["notes"])[b["id"]] and next(h for h in q["gestures"] if h["id"] == b["id"])["by"] == "pick"
    q = edited(p, {"change": b["id"], "how": "hammer"})
    assert named(q["notes"])[b["id"]]["articulation"] == {"slide": {"leaves": 0, "arrives": 0.01, "path": "even"}}


# A line that is held

def test_a_bow_goes_on():
    p = played({"vibrato": 0.1}, "Mode Collapse", phrases=8, density=0.8, fidelity=0.5)
    by_hand(p)
    found = slides(p, "slide", "hammer", "pull")
    assert found and all("string" not in g for g in p["gestures"])
    q = edited(p, *({"change": b["id"], "gain": a["gain"] / 2} for _, a, b in found[:1]))
    g, a, b = found[0]
    level = [heard(q, g, n["start"] + 0.01)["gain"] for n in (a, b)]
    assert level[1] == pytest.approx(a["gain"] / 2, abs=1e-5) and level[0] == pytest.approx(heard(p, g, a["start"] + 0.01)["gain"])  # each note as loud as it is meant to be
    one_after_another = sorted((g["at"], g["until"]) for g in p["gestures"] if named(p["notes"])[g["id"]]["how"] != "double")
    assert all(a[1] <= b[0] + 2e-6 for a, b in zip(one_after_another, one_after_another[1:]))


# With everything else

def test_in_another_form_and_after_a_branch():
    p = edited(played({"vibrato": {"depth": [0.1, 0.5]}, "off": 5}), {"change": "melody:2", "level": -6})
    q = edited(p, {"repeat": "bar:0"})
    by_hand(q)
    here, there = (named(q["notes"])[i]["articulation"] for i in ("melody:2", "melody:2@2"))
    assert here == there == {**here, "level": -6, "asked": ["level"]}
    again = edited(p, {"repeat": "bar:0"}, propagate=True)
    assert named(again["notes"])["melody:2@2"]["articulation"]["off"] != here["off"]
    branch = edited(p, {"branch": 16, "seed": 9})
    by_hand(branch)
    assert [n for n in branch["notes"] if n["beat"] < 14] == [n for n in p["notes"] if n["beat"] < 14]
    voice = edited(p, {"change": "melody", "voice": "Fiddle"})
    by_hand(voice)
    assert not any("string" in n for n in voice["notes"]) and named(voice["notes"])["melody:2"]["articulation"]["level"] == -6


@a_few("seed", range(4), 1)
def test_everything_in_any_order(seed):
    rng, until = random.Random(seed), time.monotonic() + 2
    points = lambda low, high: sorted([rng.uniform(0, 1), rng.uniform(low, high)] for _ in range(rng.randint(1, 4)))
    asked = {"vibrato": lambda: rng.choice([0, 0.4, {"depth": [0, 1], "least": 0}, None]), "slide": lambda: rng.choice([{"leaves": -0.2}, {"arrives": [0, 0.2], "path": "late"}, None]),
             "slideIn": lambda: rng.choice([{"speed": 5}, None]), "hammer": lambda: rng.choice([0.4, None]), "off": lambda: rng.choice([0, 15]), "reach": lambda: rng.choice([0, 3, 24]),
             "ring": lambda: rng.choice([0.4, 9, None]), "damp": lambda: rng.choice([0.01, 0.2])}
    of_one = {"vibrato": lambda: rng.choice([0, 0.5, None]), "off": lambda: rng.choice([30, points(-100, 100)]), "level": lambda: rng.choice([-9, points(-30, 6)]), "brightness": lambda: points(0, 1),
              "again": lambda: [0.1, 0.35], "rings": lambda: rng.choice([0.1, 3]), "damp": lambda: 0.2, "string": lambda: rng.randint(1, 6), "how": lambda: rng.choice(["slide", "slide-in", "hammer"])}
    while time.monotonic() < until:
        p = played({k: asked[k]() for k in rng.sample(list(asked), 3)}, rng.choice(TUNES), rng.choice([None, "Dobro", "Fiddle", "Banjo"]), seed=seed, phrases=2)
        for _ in range(5):
            line = [n["id"] for n in p["notes"] if n["part"] == "melody"]
            k = rng.choice(list(of_one))
            x = rng.choice([{"articulation": {k: asked[k]() for k in rng.sample(list(asked), 2)}}, some(rng, p), {"change": rng.choice(line), k: of_one[k]()}] if line else [some(rng, p)])
            try:
                q = vary(p, interventions=x, propagate=rng.random() < 0.3)
            except Invalid:
                continue
            by_hand(q)
            assert all(compare(p, q)["notes"]["because"].values()), x
            p = json.loads(json.dumps(q))


@pytest.mark.parametrize("spec, says", [
    (3, "articulation is an object"), ({"bend": 1}, "articulation has no bend"), ({"vibrato": "wide"}, "vibrato is an object with depth"), ({"vibrato": {"rate": 5}}, "vibrato needs depth"),
    ({"vibrato": [0.4, 0.1]}, r"\[the least, the most\]"), ({"slide": {"path": "slow"}}, "is one of even, smooth, early, late"), ({"slide": {"path": [[0, 0], [1, 0.5]]}}, r"from \[0, 0\] to \[1, 1\]"),
    ({"slide": 0.1}, "slide is an object"), ({"strings": [62, "D"]}, "a string is a number"), ({"off": -1}, "off is a number from 0")])
def test_an_articulation_that_makes_no_sense(spec, says):
    with pytest.raises(Invalid, match=says):
        played(spec)
    with pytest.raises(Invalid, match=says):
        edited(played(None, phrases=1), {"articulation": spec})


def test_what_cannot_be_asked_of_a_note():
    p, plain = played({}), played(None)
    picked, slid = (next(n["id"] for n in p["notes"] if n.get("how") == how) for how in ("pick", "slide"))
    high = next(n["id"] for n in p["notes"] if n["part"] == "melody" and n["midi"] > 66)
    for q, x, says in ((plain, {"change": picked, "vibrato": 0.3}, r"vibrato is for a performance with an articulation, such as perform\(state, \{ articulation: \{\} \}\)"),
                       (plain, {"insert": {"part": "melody", "midi": 62, "beat": 1, "level": 3}}, "level is for a performance with an articulation"),
                       (p, {"change": "bass:0", "vibrato": 0.3}, "takes midi, beat, beats, gain, late, missed, not vibrato"), (p, {"change": picked, "slide": {"leaves": -0.1}}, "a slide is for a note that is slid to"),
                       (p, {"change": picked, "string": 7}, "has 6 strings, and no string 7"), (p, {"change": high, "string": 6}, "string 6 has the notes from 43 to 58"),
                       (p, {"change": picked, "again": [0.2, 0.1]}, "one after another"), (p, {"change": slid, "level": [[0.2, 0], [0.1, 0]]}, "in the order of their times"),
                       (p, {"articulation": {}, "seed": 1}, "articulation is an intervention by itself")):
        with pytest.raises(Invalid, match=says):
            edited(q, x)
    with pytest.raises(Invalid, match="strings are for what is played by string"):
        played({"strings": [76, 69, 62, 55]}, "Mode Collapse")
    with pytest.raises(Invalid, match="changes too often for one single note"):
        long = max(p["gestures"], key=lambda g: g["until"] - g["at"])["id"]
        edited(p, {"change": long, "level": [[i / 100, 40 * (i % 2)] for i in range(300)], "rings": 4})
