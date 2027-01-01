"""Tunes that others bring (ambient/material.py; tunes.md)."""

import json
import random
import re
from pathlib import Path

import pytest
from test_perform import but, changed, named, some, whole

from ambient import calls, compose, form, material, music, tunes
from ambient.perform import compare, perform, trace, vary
from ambient.state import MOODS, Invalid
from turns import a_few

BAND = MOODS["Cognitive Surrender"]
GRACE = {  # in three, with a pickup
    "name": "Amazing Grace", "credit": "New Britain, traditional; public domain", "key": "G", "metre": 3, "tempo": 84,
    "chords": "G | G | C | G | G | G | D | D | G | G | C | G | G | D | G | G",
    "notes": [[-1, 1, 62], [0, 2, 67], [2, .5, 71], [2.5, .5, 67], [3, 2, 71], [5, 1, 69], [6, 2, 67], [8, 1, 64], [9, 2, 62], [11, 1, 62],
              [12, 2, 67], [14, .5, 71], [14.5, .5, 67], [15, 2, 71], [17, 1, 69], [18, 5, 74], [23, 1, 71],
              [24, 2, 74], [26, .5, 71], [26.5, .5, 67], [27, 2, 71], [29, 1, 69], [30, 2, 67], [32, 1, 64], [33, 2, 62], [35, 1, 62],
              [36, 2, 67], [38, .5, 71], [38.5, .5, 67], [39, 2, 71], [41, 1, 69], [42, 5, 67]]}
RUN = [69, 66, 62, 66, 69, 71, 69, 66, 67, 71, 74, 71, 69, 64, 61, 64, 62, 66, 69, 66, 69, 71, 69, 66]
CROOKED = {  # in two, in sections, with a pickup, short bars and two endings
    "name": "Crooked", "key": "D", "tempo": 200, "form": "AABB",
    "sections": {
        "A": {"bars": [4, 4, 4, 4, 4, 4, 2], "chords": "D | D | G | A | D | D | A", "notes": [[-1, .5, 64], [-.5, .5, 66], *[[b, 1, m] for b, m in enumerate(RUN)]],
              "endings": [{"bars": 1, "chords": "D", "notes": [[0, 2, 62]]},
                          {"bars": [4, 2], "chords": "A | D", "notes": [[0, 1, 64], [1, 1, 61], [2, 2, 64], [4, 2, 62]], "arrival": 4}]},
        "B": {"bars": 8, "chords": "| G | G D/F# | Em | A7 | G | D | A | D |", "phrases": [3, 5],
              "notes": [{"beat": b, "beats": 1, "midi": m, **({"how": "slide-in", "bend": 1} if b % 8 == 0 else {"how": "hammer"} if b % 8 == 1 else {})}
                        for b, m in enumerate((71, 74, 79, 74, 71, 74, 78, 74, 76, 79, 76, 71, 73, 76, 79, 76, 79, 78, 76, 74, 74, 69, 66, 69, 69, 73, 76, 73, 74, 69))]}}}
FIRST = [[0, 1.5, 69, "slide-in", 2], [1.5, .5, 66], [2, 1, 64], [3, .5, 61], [3.5, .5, 64, "slide"], [4, 1, 57], [5, 1, 61], [6, 1.5, 64], [7.5, .5, 66, "hammer"],
         [8, 1, 69], [8, 1, 64, "double"], [9, .5, 71], [9.5, .5, 73, "slide"], [10, 1, 71], [11, 1, 69], [12, 3, 66], [15, 1, 64],
         [16, 1.5, 61], [17.5, .5, 64, "slide"], [18, 1, 61], [19, 1, 57], [20, 1, 59], [21, 1, 64], [22, 1, 68, "slide-in", 1], [23, 1, 71],
         [24, .5, 69], [24.5, .5, 66, "slide"], [25, 1, 62], [26, 4, 52], [27, 1, 59], [28, 1, 61], [29, 3, 57]]
THEN = [[0, 2, 74, "slide-in", 2], [2, .5, 73], [2.5, .5, 74, "hammer"], [3, 1, 71], [4, 1, 69], [5, 1, 66], [6, 2, 69], [6, 2, 62, "double"],
        [8, 1.5, 73], [9.5, .5, 76, "slide"], [10, 1, 73], [11, 1, 69], [12, 1, 64], [13, 3, 69],
        [16, 1, 71, "slide-in", 2], [17, 1, 68], [18, .5, 64], [18.5, .5, 66, "hammer"], [19, 1, 68], [20, 1.5, 71], [21.5, .5, 74, "slide"], [22, 2, 71], [22, 2, 64, "double"],
        [24, 1, 69], [25, .5, 73], [25.5, .5, 71, "slide"], [26, 1, 68], [27, 1, 64], [28, 4, 69], [28, 4, 61, "double"]]
SLIDES = {  # in two, as somebody might write down what they play on a dobro: slides, hammer-ons, double stops, a string that rings on
    "name": "Slides", "key": "A", "tempo": 170, "swing": 0.1, "parts": [8, 8, 8, 8],
    "chords": "A | / | / | D | A | E | D | A | / | / | / | D | A | E | D | A" + 2 * " | D | / | A | / | E | / | A E | A",
    "notes": [[beat + 32 * i, *n] for i, its in enumerate((FIRST, FIRST, THEN, THEN)) for beat, *n in its]}
CHART = {"key": "Bb", "chords": "Bb | Gm7 | Cm7 F7 | Bb", "tempo": 120}
MELODY = {"key": "Am", "tempo": 100, "notes": [[0, 1, 69], [1, 1, 72], [2, 1, 76], [3, 1, 72], [4, 2, 74], [6, 2, 77], [8, 1, 76], [9, 1, 71], [10, 2, 68], [12, 4, 69]]}
ODD = {"key": "G", "bars": [4, 4, 6, 4, 3, 4], "chords": "G | C | G / D | Em | C / D | G", "tempo": 132,
       "notes": [[b, 1, m] for b, m in enumerate((67, 71, 74, 71, 72, 76, 72, 67, 67, 71, 74, 69, 66, 62, 64, 67, 71, 67, 72, 74, 66, 67, 71, 67, 67))]}
ALL = {"Amazing Grace": GRACE, "Crooked": CROOKED, "Slides": SLIDES, "chart": CHART, "melody": MELODY, "odd": ODD}


def played(tune, seed=1, state=BAND, **options):
    p = perform(state, seed=seed, tune=tune, **options)
    whole(p)
    return p


def line(p, *keys):
    return [tuple(n[k] for k in keys) for n in p["notes"] if n["part"] == "melody"]


# What is brought is what is played

@a_few("name", tunes.TUNES, 3)
@pytest.mark.parametrize("options", [{}, {"fidelity": 0.4, "density": 0.3, "phrases": 11}, {"fidelity": 1, "seed": "x"}])
def test_the_synths_own_tunes_can_be_brought(name, options):
    """All that is played is the same, and once through what `inspect` makes of it."""
    own, t = perform(MOODS[name], **{"seed": 3, **options}), compose.tune(MOODS[name])
    for tune in (t, material.inspect(t), json.loads(json.dumps(t))):
        p = perform(MOODS[name], tune=tune, **{"seed": 3, **options})
        assert p["composition"].pop("once") == t["beats"]
        assert but(p, "provenance") == but(own, "provenance")


def test_in_two_the_band_keeps_counting_across_an_odd_length_part():
    state = MOODS["Golden Land o' Dreams"]
    own = perform(state, seed=3, phrases=7)
    brought = perform(state, seed=3, phrases=7, tune=compose.tune(state))
    assert form.Bars(brought["composition"]).in_band(100) == 4  # C begins in the middle of the band's bar
    assert brought["notes"] == own["notes"]


@pytest.mark.parametrize("name", ALL)
def test_what_is_found_is_found_again(name):
    t = material.inspect(ALL[name])
    assert material.inspect(t) == t == material.inspect(json.loads(json.dumps(t)))
    one, other = played(ALL[name], phrases=7), played(t, phrases=7)
    assert but(one, "provenance") == but(other, "provenance")


@pytest.mark.parametrize("name", [n for n, t in ALL.items() if t != CHART])
def test_at_fidelity_1_every_note_is_played_as_it_was_brought(name):
    t = material.inspect(ALL[name])
    p = played(ALL[name], fidelity=1, phrases=len(t["phrases"]), musicians={"melody": "Nylon guitar"})
    into = -int(min(0, t["notes"][0]["beat"]) // 1)
    up = line(p, "midi")[0][0] - t["notes"][0]["midi"]
    assert up % 12 == 0
    assert line(p, "beat", "midi") == [(n["beat"] + into, n["midi"] + up) for n in t["notes"]]
    assert p["composition"]["credit"] == t["credit"] and p["composition"]["tempo"] == t["tempo"] and p["composition"]["tune"] == t["name"]


def test_any_time_and_length_is_kept():
    notes = [[0, 1 / 3, 60], [1 / 3, 1 / 3, 62], [2 / 3, 1 / 3, 64], [1, .25, 65], [1.25, .75, 64], [2.1, .4, 62], [3, 5, 60], [4, 1, 67]]  # and one rings on
    p = played({"key": "C", "notes": notes, "bars": 2, "chords": "C | C"}, fidelity=1, musicians={"melody": "Nylon guitar"}, parts=["melody"])
    assert [n["beat"] for n in p["notes"]] == pytest.approx([n[0] for n in notes], abs=1e-6)
    assert [n["beats"] for n in p["notes"]] == pytest.approx([n[1] for n in notes], abs=1e-6)


# Where the bars are

def test_before_the_first_bar_the_melody_is_alone():
    p = played(GRACE, phrases=5, density=.5)
    c = p["composition"]
    assert c["beats"][:3] == ["47@0", "0", "1"] and c["bars"][0] == {"id": "bar:47@0", "beat": 0, "beats": 1, "from": 2} and c["chords"][0]["id"] == "chord:47@0"
    assert c["phrases"][0] | {"approach": 0} == {"id": "phrase:0", "beat": 0, "beats": 13, "part": "A", "time": 1, "repeats": None, "arrival": "melody:9", "approach": 0}
    assert {n["part"] for n in p["notes"] if n["beat"] < 1} == {"melody"} and {n["part"] for n in p["notes"] if n["beat"] < 1.6} >= {"melody", "bass", "pulse"}
    assert next(n for n in p["notes"] if n["part"] == "bass")["midi"] % 12 == 7  # and the bass begins on the root
    assert not [d for d in p["decisions"] if d["part"] != "melody" and d["beat"] < 1]
    written = {n["id"]: n for n in c["melody"]}
    assert written["melody:47@0"]["beat"] == 0 and written["melody:47"]["beat"] == 48 and "melody:47@2" not in written  # it leads into another time, if there is one
    assert "melody:47" not in named(played(GRACE)["notes"])
    late = perform(BAND, seed=1, tune=GRACE, timing={"musicians": {"melody": {"bar": [0, 0, .05]}}}, fidelity=1)
    assert [n["timing"].get("bar") for n in late["notes"] if n["part"] == "melody"][:3] == [.05, None, .05]


@pytest.mark.parametrize("bass, chords", [("Walking", "Stabs"), ("Acid line", "Comp"), ("Held", "Held"), ("Funk", "Offbeat")])
def test_whatever_the_band_plays_it_comes_in_on_the_first_bar(bass, chords):
    state = {**BAND, "beat": {"drums": "Funk", "bass": bass, "chords": chords, "pulse": "Arp"}}
    state["layers"] = {**BAND["layers"], "pad": {"voice": "Warm", "level": 0.8}, "bass": {"voice": "Electric", "level": 0.8}}
    p = played(GRACE, state=state, phrases=2)
    q = vary(p, interventions={"omit": "chord:0"})  # and if the pickup's chord goes on
    for x in (p, q, vary(p, interventions={"repeat": "phrase:0"}, propagate=True)):
        whole(x)
        assert {n["part"] for n in x["notes"] if n["beat"] < 1} == {"melody"} and {"bass", "pad", "drums", "pulse"} <= {n["part"] for n in x["notes"] if 1 <= n["beat"] < 3}


def test_a_grace_note_stays_before_its_beat_however_it_swings():
    notes = [[0, 1, 60], [1, .9, 62], [1.9167, .0833, 63], [2, 1, 64], [3, .5, 60], [3.5, .25, 60], [3.75, .25, 62]]
    for more in ({"swing": 1}, {"swing": 1, "in_two": True}, {"swing": 1, "metre": 3}):
        p = played({"key": "C", "tempo": 120, "notes": notes, "chords": [{"beat": 0, "name": "C"}], **more}, fidelity=1, parts=["melody"], musicians={"melody": "Fiddle"})
        starts = [n["start"] for n in sorted(p["notes"], key=lambda n: n["beat"])]
        assert starts == sorted(set(starts)), more


def test_the_band_begins_its_bar_where_the_tune_does():
    for tune in (CROOKED, ODD):
        p = played(tune, musicians={"bass": "Upright"})
        c, lies = p["composition"], form.Bars(p["composition"])
        tops = [i for i, b in enumerate(c["beats"]) if lies.in_band(form.source(b)) == 0 and "@0" not in b]
        starts = {x["beat"] for x in c["bars"]} | {x["beat"] for x in c["phrases"]}
        assert {x["beat"] for x in c["phrases"][1:]} <= set(tops) and set(tops) <= starts | {t for t in tops if t - 4 in starts}
        assert {n["beat"] for n in p["notes"] if n["part"] == "bass"} >= set(tops)  # there it always plays
    assert [b["beats"] for b in c["bars"]] == ODD["bars"] and c["lines"] == [[0, 0], [4, 0], [8, 0], [14, 0], [18, 0], [21, 0]]


def test_sections_come_in_their_order_each_time_with_its_own_ending():
    t = material.inspect(CROOKED)
    assert [(p["name"], p["beats"]) for p in t["parts"]] == [("A", 30), ("A", 32), ("B", 32), ("B", 32)] and t["beats"] == 126
    assert [(p["beat"], p["beats"], p["repeats"]) for p in t["phrases"]] == [(0, 16, None), (16, 14, None), (30, 16, 0), (46, 16, 1), (62, 12, None), (74, 20, None), (94, 12, 4), (106, 20, 5)]
    assert t["phrases"][3]["arrival"] == 60
    at = {n["beat"]: n["midi"] for n in t["notes"]}
    assert (at[26], at[29], at[29.5], at[30]) == (62, 64, 66, 69) and 28 not in at  # the first ending, the pickup, and again
    assert (at[56], at[60], at[62]) == (64, 62, 71) and (at[-1], at[-.5]) == (64, 66)
    assert next(n["beats"] for n in t["notes"] if n["beat"] == 26) == 2
    third = material.inspect({**CROOKED, "form": ["A", "B", "A", "A"]})
    assert [p["beats"] for p in third["parts"]] == [30, 32, 32, 32]  # the last ending, from then on


def test_phrases_and_parts_are_where_it_says():
    t = material.inspect({**GRACE, "phrases": [2, 6, 8], "parts": [8, 8]})
    assert [(p["bar"], p["bars"], p["part"]) for p in t["phrases"]] == [(0, 2, 0), (2, 6, 0), (8, 8, 1)] and [p["name"] for p in t["parts"]] == ["A", "A"]  # they begin alike
    assert "phrases" not in t["found"] and "arrivals" in t["found"]
    t = material.inspect({**GRACE, "phrases": [{"beat": 0, "arrival": 6}, {"beat": 12, "arrival": 18}, {"beat": 24, "arrival": 33, "repeats": None}, {"beat": 36, "arrival": 42}],
                          "parts": [{"beat": 0, "name": "verse"}, {"beat": 24, "name": "chorus"}]})
    assert [p["arrival"] for p in t["phrases"]] == [6, 18, 33, 42] and t["phrases"][2]["repeats"] is None and t["found"] == ["bars"]
    assert material.inspect(GRACE)["phrases"][2]["repeats"] == 0


# Chords, or a melody, alone

def test_over_chords_alone_the_line_is_made_up():
    p = played(CHART, phrases=8)
    c = p["composition"]
    assert c["melody"] is None and [x["name"] for x in c["chords"][:5]] == ["B♭", "Gm7", "Cm7", "F7", "B♭"] and c["times"] == 8
    assert {x["kind"] for x in c["phrases"]} == {"answer"} and all(b["form"] for b in c["bars"])
    assert len({tuple(n[1:] for n in line(p, "id", "beats", "midi") if n[0].endswith(f"@{i}")) for i in (2, 3, 4)}) == 3  # another idea each time
    assert played({**CHART, "phrases": [2, 2]})["composition"]["phrases"][0]["kind"] == "question"
    state = {**MOODS["Dawn"], "melody": {**MOODS["Dawn"]["melody"], "style": "Scattered"}}
    assert "kind" not in played(CHART, state=state)["composition"]["phrases"][0]
    with pytest.raises(Invalid, match="fidelity is for a line that plays a tune"):
        perform(BAND, seed=1, tune=CHART, fidelity=1)


def test_the_written_bass_sounds_between_the_bands_beats_and_resolves():
    s = MOODS["Chatbot Psychosis"]
    for tune in (None, compose.tune(s)):
        played = perform(s, seed=3, tune=tune, fidelity=1)
        for start in (60, 92):
            bass = [(n["beat"] - start, n["beats"], n["midi"] % 12) for n in played["notes"]
                    if n["part"] == "bass" and start <= n["beat"] < start + 4]
            assert bass == [(0, 1, 11), (1, 1, 7), (2, 2, 4)]


def test_a_melody_alone_is_given_chords():
    t = material.inspect(MELODY)
    assert [c["name"] for c in t["chords"]] == ["Am", "Dm", "E", "Am"] and "chords" in t["found"]
    # Keep the original comparison stable as more tunes join the catalogue.
    matches = {}
    for name in tunes.TUNES:  # against their own charts, whose sevenths it does not give
        t = compose.tune(MOODS[name])
        found = material.inspect({k: t[k] for k in ("key", "scale", "metre", "tempo", "notes", "bars")})["chords"]
        at = lambda chords, b: set(next(c for c in reversed(chords) if c["beat"] <= b)["pitches"])
        matches[name] = sum(at(found, b) <= at(t["chords"], b) for b in range(t["beats"]))
    assert matches == {"Big Sciota": 104, "Cedar Point Reel": 70, "Chatbot Psychosis": 60, "Cognitive Surrender": 90,
                       "Down Yonder": 120, "Em's Dash": 27, "Golden Land o' Dreams": 208, "Lando's Wager": 30, "Mode Collapse": 66, "Perplexity Waltz": 137, "Red Wing": 92,
                       "Shitposter's Hornpipe": 72, "Solventless Hop": 36}


def test_a_chord_is_the_notes_that_its_name_says():
    want = {"C": "0 4 7", "F#m": "6 9 1", "Bb7": "10 2 5 8", "Csus4": "0 5 7", "C6": "0 4 7 9", "Cadd9": "0 4 7 2", "C9": "0 4 7 10 2", "Cm7b5": "0 3 6 10",
            "C°7": "0 3 6 9", "Caug": "0 4 8", "C5": "0 7", "Cmaj7": "0 4 7 11", "G/B": "11 7 2", "D7/F#": "6 2 9 0", "Cm(maj7)": "0 3 7 11", "A♭m": "8 11 3"}
    for name, pitches in want.items():
        assert material.named(name) == tuple(map(int, pitches.split())), name
    c = played({"key": "C", "chords": "Csus4 C | G/B | C9 | C", "bars": 4}, musicians={"bass": "Upright"})
    assert [x["name"] for x in c["composition"]["chords"]] == ["Csus4", "C", "G/B", "C9", "C"]
    assert next(n["midi"] % 12 for n in c["notes"] if n["part"] == "bass" and n["beat"] == 4) == 11
    assert {n["midi"] % 12 for n in c["notes"] if n["part"] == "pad" and n["beat"] < 2} <= {0, 5, 7}


def test_a_chart_is_read_as_people_write_it():
    names = lambda chart, **more: [(c["beat"], c["name"]) for c in material.inspect({"key": "C", "chords": chart, **more})["chords"]]
    assert names("| C | F G | % || Am | / G |\n| C |") == [(0, "C"), (4, "F"), (6, "G"), (8, "F"), (10, "G"), (12, "Am"), (18, "G"), (20, "C")]
    assert names(["C", "F G"]) == names("C|F G") == [(0, "C"), (4, "F"), (6, "G")]
    assert names("C G | C / F", metre=3) == [(0, "C"), (2, "G"), (3, "C"), (5, "F")]


# Another key, other instruments, another range

def test_in_another_key_it_is_the_same_tune():
    here, there = played(GRACE, fidelity=1), played(GRACE, fidelity=1, key="A")
    assert [(b, m + 2) for b, m in line(here, "beat", "midi")] == line(there, "beat", "midi") and there["composition"]["key"] == "A"
    assert [x["name"] for x in there["composition"]["chords"]][:4] == ["A", "A", "A", "D"]
    assert perform(MOODS["Solventless Hop"], seed=1, key="D")["composition"]["key"] == "D"


def test_who_plays_and_how_high():
    p = played(GRACE, musicians={"melody": "Fiddle", "pulse": "Off", "bass": "Off"}, range=[72, 91], fidelity=.5)
    assert {k: v["voice"] for k, v in p["musicians"].items()} == {"melody": "Fiddle", "pad": "Acoustic guitar"}
    assert min(m for m, in line(p, "midi")) >= 72 and max(m for m, in line(p, "midi")) <= 91
    q = vary(p, interventions={"change": "melody", "voice": "Dobro"})
    assert q["musicians"]["melody"]["voice"] == "Dobro" and min(m for m, in line(q, "midi")) >= 72 - 12
    free = [m for m, in line(played(CHART, range=[40, 55], phrases=6), "midi")]
    assert 40 <= min(free) and max(free) <= 55


def test_the_state_says_what_is_played():
    state = played(GRACE)["provenance"]["state"]
    assert state["key"] == "G" and state["harmony"]["metre"] == 3 and state["harmony"]["style"] == "Loop" and len(state["harmony"]["loop"]) == 16
    assert state["shape"]["tempo"] == pytest.approx(.34) and state["layers"] == json.loads(json.dumps(BAND["layers"]))
    assert music.slots_of(played({**GRACE, "scale": "dorian"})["provenance"]["state"]["tones"]) == music.preset_slots("dorian")
    assert played({**GRACE, "tuning": "equal"})["provenance"]["state"]["tones"] == music.default_tones(music.preset_slots("major"), "equal")


# What is done with it afterwards

@a_few("name", ALL, 2)
def test_it_can_be_edited_as_any_other(name):
    """Whatever is done after whatever else: a whole performance, the same if it is done at once, and explained."""
    done = 0
    for which in range(3):
        rng = random.Random(f"{name} {which}")
        p = first = played(ALL[name], seed=which, phrases=rng.randint(2, 5), **({"fidelity": rng.choice([1, .5]), "density": rng.choice([.3, .5])} if name != "chart" else {}))
        for _ in range(4):
            x = some(rng, p)
            try:
                q = vary(json.loads(json.dumps(p)), interventions=x, propagate=rng.random() < .5)
            except Invalid as e:
                assert len(str(e)) > 20
                continue
            whole(q)
            assert set(compare(p, q)["notes"]["because"]) >= {i for i in changed(p, q) if i not in named(p["notes"]) or i not in named(q["notes"])}
            p, done = q, done + 1
        assert but(vary(first, interventions=p["provenance"]["interventions"]), "provenance") == but(p, "provenance")
        assert trace(p)["composition"]["credit"] == first["composition"]["credit"]
    assert done >= 6


def test_a_tune_that_is_a_little_different_can_be_compared():
    other = json.loads(json.dumps(GRACE))
    other["notes"][5][2] = 72
    found = compare(played(GRACE, fidelity=1), played(other, fidelity=1))
    assert [x["id"] for x in found["notes"]["changed"]] == ["melody:5"] and found["composition"]["melody"]["changed"][0]["midi"][1] - found["composition"]["melody"]["changed"][0]["midi"][0] == 3


# What makes no sense

NOTES = [[0, 1, 60], [1, 1, 62], [2, 2, 64]]


@pytest.mark.parametrize("tune, words", [
    ("G C", "a tune is an object"), ({"notes": NOTES}, "a tune needs its key"), ({"key": "H", "notes": NOTES}, "a tune's key is a note"), ({"key": "C"}, "needs notes, chords or both"),
    ({"key": "Am", "scale": "major", "notes": NOTES}, "not both"), ({"key": "A blah", "notes": NOTES}, "a scale is one of"), ({"key": "C", "notes": NOTES, "colour": 1}, "a tune has no colour"),
    ({"key": "C", "chords": "C | | F"}, "bar 1 in the chords of a tune is empty"), ({"key": "C", "chords": "% | C"}, "none before it"), ({"key": "C", "chords": "/ | C"}, "begins on beat 0"),
    ({"key": "C", "chords": "C F G | C"}, "4 beats and 3 chords or signs"), ({"key": "C", "chords": "Cfoo"}, 'there is no chord "Cfoo"'), ({"key": "C", "chords": "C | F", "bars": 3}, "has 3 bars, and its chords are 2"),
    ({"key": "C", "chords": "C", "notes": [*NOTES, [8, 1, 60]]}, "its notes go on to beat 9"), ({"key": "C", "notes": [[-5, 1, 60], *NOTES]}, "longer than the bar before it"),
    ({"key": "C", "notes": [[-1, 1, 60]]}, "needs notes, chords or both"), ({"key": "C", "notes": NOTES, "phrases": [2]}, "phrases are 2 bars, and there are 1"),
    ({"key": "C", "notes": NOTES, "phrases": [{"beat": 0, "arrival": 1.5}]}, "no note of its melody begins there"), ({"key": "C", "notes": NOTES, "bars": 2, "phrases": [{"beat": 0}, {"beat": 3}]}, "begin where a bar does"),
    ({"key": "C", "notes": [[0, 1, 60], [0, 1, 60]]}, "are the same"), ({"key": "C", "notes": [{"beat": 0, "midi": 60, "id": "x"}]}, "a note's id"),
    ({"key": "C", "sections": {"A": {"notes": NOTES}}, "form": "AC"}, 'has a section "C"'), ({"key": "C", "sections": {"A": {"notes": NOTES}}, "notes": NOTES}, "not both"), ({"key": "C", "form": "A", "notes": NOTES}, "it has none"),
    ({"key": "C", "sections": {"A": {"notes": NOTES, "chords": "C"}, "B": {"notes": NOTES}}}, "section B has none"), ({"key": "C", "metre": 6, "notes": NOTES}, "a bar that is longer or shorter is said in bars"),
    ({"key": "C", "chords": [{"beat": 0.3, "name": "C"}]}, "half way to the next"), ({"key": "C", "in_two": True, "metre": 3, "notes": NOTES}, "only a tune in four"),
])
def test_what_makes_no_sense_is_refused_in_words(tune, words):
    for call in (material.inspect, lambda t: perform(BAND, seed=1, tune=t)):
        with pytest.raises(Invalid, match=words):
            call(tune)


def test_options_that_make_no_sense():
    with pytest.raises(Invalid, match="at most 4096 beats, and 100 phrases of this tune have more"):
        perform(BAND, seed=1, tune={"key": "C", "bars": 50, "phrases": [50], "chords": "C | " * 50}, phrases=100)
    for options, words in [({"key": "H"}, "a key is a note"), ({"range": [60, 65]}, "at least 12 higher"), ({"range": 60}, "its lowest, its highest"), ({"musicians": {"tuba": "x"}}, "there is no part"),
                           ({"musicians": {"bass": "Theremin"}}, "the bass has no voice"), ({"musicians": ["Dobro"]}, "each part by its name")]:
        with pytest.raises(Invalid, match=words):
            perform(BAND, seed=1, **options)


def test_what_tunes_md_says():
    said = (Path(__file__).parent.parent / "tunes.md").read_text(encoding="utf-8")
    brought = []
    for code in re.findall(r"^const tune = (\{.*?^\});$", said, re.M | re.S):  # as they are written there, for JavaScript
        code = re.sub(r"//.*", "", re.sub(r"`([^`]*)`", lambda m: json.dumps(m[1]), code))
        brought.append(material.inspect(json.loads(re.sub(r",(\s*[}\]])", r"\1", re.sub(r"([{,]\s*)(\w+):", r'\1"\2":', code)))))
    as_js = lambda x: json.dumps(x)
    hymn, reel = brought
    assert hymn == material.inspect(GRACE)
    for x in ([[p["beat"], p["beats"], p["repeats"], p["arrival"]] for p in hymn["phrases"]], hymn["found"], [[p["name"], p["beat"], p["beats"]] for p in reel["parts"]], reel["bars"]):
        assert f"// {as_js(x)}" in said, as_js(x)
    table = re.findall(r"^\| (`.*?) \|", said, re.M)
    assert {k for row in table for k in re.findall(r"`(\w+)`", row)} >= {*material.SAYS, "tune", "key", "musicians", "range"}
    assert f"`{'`, `'.join(material.HOWS[:1])}`" in said and all(f"`{x}`" in said for x in (*music.SCALES, *music.FAMILIES))
    chords = re.search(r"A chord can be named as (.*?), and in some other ways", said, re.S)[1]
    for name in re.findall(r"`(\S+)`", chords):
        assert music.chord_symbol(list(material.named(name)), {}).startswith("C"), name


def test_as_a_page_asks():
    app = calls.App()
    ask = lambda name, given, **options: json.loads(app.answer(json.dumps([name, given, options])))
    assert ask("inspect", [GRACE])["answer"] == material.inspect(GRACE)
    assert ask("inspect", [{}])["error"].startswith("a tune needs its key")
    p = ask("perform", [BAND], seed=1, tune=GRACE, key="A", musicians={"melody": "Fiddle"}, range=[60, 84])["answer"]
    assert p == perform(BAND, seed=1, tune=GRACE, key="A", musicians={"melody": "Fiddle"}, range=[60, 84])
