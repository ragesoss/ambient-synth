"""What musicians play because of what others play: another chord, less than they meant to, or the same bar again (ambient/ensemble.py;
ensemble.md)."""

import random

import pytest
from test_ensemble import BEAT, HOP, PLANS, WALK, by_hand, did, json_of, starts

from ambient import changes, form
from ambient.ensemble import ensemble, musician
from ambient.perform import compare, perform, trace, vary
from ambient.state import MOODS, Invalid

SHUFFLE = perform(MOODS["Cherokee Shuffle"], seed=1, phrases=4)  # over A for 16 beats, from beat 28 on
MINOR = vary(SHUFFLE, interventions={"change": "chord:28", "to": "Bm"}, propagate=True)
GOES_ALONG = {"bass": {"follows": {"pad": {"chords": 0.5}}}, "melody": {}}


def of(p, part, start=0, end=1e9):
    return [(n["beat"], n["midi"]) for n in p["notes"] if n["part"] == part and start <= n["beat"] < end]


# Another chord

def test_it_goes_along_with_another_chord():
    """The chords play another than the bass knows of: with the first that it hears of it, it takes that for what it is."""
    e = ensemble(SHUFFLE, seed=1, musicians={"pad": {"plan": MINOR}, **GOES_ALONG})
    (r,) = did(e, "goes along")
    assert {k: r[k] for k in ("who", "with", "chord", "to", "since", "beat")} == {"who": "bass", "with": "pad", "chord": "chord:28", "to": "Bm", "since": "28", "beat": "30"} and 0.9 < r["sure"] < 1
    heard = next(x for x in did(e, "hears", "bass") if x["note"] == "pad:29:0")
    assert heard["at"] < r["at"] <= starts(e, "bass")[32] - 0.15, "it has heard the chord on beat 29, and that is in time for its next note"
    knew = vary(SHUFFLE, interventions={"insert": {"chord": "Bm", "beat": 30, "beats": 14}}, propagate=True)
    assert of(e, "bass") == of(knew, "bass") != of(SHUFFLE, "bass"), "from there on it plays what it would have played over that"
    assert of(e, "bass", 44) == of(SHUFFLE, "bass", 44) and of(e, "melody") == of(SHUFFLE, "melody") and of(e, "pad") == of(MINOR, "pad")
    assert [(x["id"], x["name"]) for x in e["musicians"]["bass"]["chords"] if 28 <= x["beat"] < 44] == [("chord:28", "A"), ("chord:30:new", "Bm")]
    assert "chords" not in e["musicians"]["melody"] and e["composition"] == SHUFFLE["composition"]
    assert {n["id"]: n["because"] for n in e["notes"] if "because" in n} == {f"bass:{beat}": [r["id"]] for beat in (32, 36, 40)}
    for deaf in ({}, {"follows": 0.3}, {"follows": {"melody": {"chords": 0.5}}}):
        assert not did(ensemble(SHUFFLE, seed=1, musicians={"pad": {"plan": MINOR}, "bass": deaf}), "goes along"), "only if it is to, and with whom it is to"


@pytest.mark.parametrize("name", PLANS)
def test_nobody_hears_another_chord_where_there_is_none(name):
    plan = PLANS[name]
    how = {"phase": 0.3, "tempo": 0.1, "beyond": 0.5, "chords": 0.5}
    e = ensemble(plan, seed=1, musicians={part: {"follows": how} for part in {n["part"] for n in plan["notes"]} - {"texture", "drums"}})
    assert not did(e, "goes along")
    if "timing" not in plan["provenance"]["options"]:  # (who has a timing of their own is followed in that)
        assert e["events"] == plan["events"], "and as all is as expected, they play what they meant to, when they meant to"


@pytest.mark.parametrize("tune, seed, chord, to", [("Mode Collapse", 48, "chord:24", 5), ("Perplexity Waltz", 5, "chord:6", 2), ("Cognitive Surrender", 25, "chord:12", 3)])
@pytest.mark.parametrize("chords", [None, 0.5])
def test_another_chord_throws_nobody(tune, seed, chord, to, chords):
    """It fits somewhere else in the tune; but that is not where they are. And of the bass, who plays on as before, nobody expects that it goes there too."""
    plan, keeps = perform(MOODS[tune], seed=seed, phrases=4), {"phase": 0.25, "tempo": 0.1}
    there = vary(plan, interventions={"change": chord, "to": to}, propagate=True)
    how = keeps if chords is None else {**keeps, "chords": chords}
    e = ensemble(plan, seed=1, musicians={"pad": {"plan": there}, "melody": {"follows": {"pad": how, "bass": keeps}}})
    assert e["musicians"]["melody"]["clock"] == plan["clock"] and bool(did(e, "goes along")) == bool(chords)
    late = [r["as"] for r in did(e, "hears", "melody") if r["from"] in ("pad", "bass") and r.get("late")]
    assert len(late) < 3, "and for a note or two at most it takes them to be somewhere else"


def test_it_goes_back_when_they_do():
    there = vary(SHUFFLE, interventions={"insert": {"chord": "Bm", "beat": 28, "beats": 8}}, propagate=True)
    e = ensemble(SHUFFLE, seed=1, musicians={"pad": {"plan": there}, **GOES_ALONG})
    assert [(r["to"], r["since"], r["beat"]) for r in did(e, "goes along")] == [("Bm", "28", "30"), ("A", "37", "38")]
    assert [(x["name"], x["beat"], x["beats"]) for x in e["musicians"]["bass"]["chords"] if 28 <= x["beat"] < 44] == [("A", 28, 2), ("Bm", 30, 8), ("A", 38, 6)]
    assert of(e, "bass", 40) == of(SHUFFLE, "bass", 40)


def test_two_who_go_along_with_each_other():
    """The chords hear the bass alone, and take the root for the chord that the key has there; the bass hears that this is what they play."""
    e = ensemble(SHUFFLE, seed=1, musicians={"bass": {"plan": MINOR}, "pad": {"follows": {"bass": {"chords": 0.5}}}})
    (r,) = did(e, "goes along")
    assert r["who"] == "pad" and r["to"] == "Bm" and 0.5 < r["sure"] < 0.8 and of(e, "pad", 32, 44) == of(MINOR, "pad", 32, 44)
    unsure = ensemble(SHUFFLE, seed=1, musicians={"bass": {"plan": MINOR}, "pad": {"follows": {"bass": {"chords": 0.8}}}})
    assert not did(unsure, "goes along") or did(unsure, "goes along")[0]["at"] > r["at"], "who wants to be surer needs to hear more"


def test_a_tune_says_nothing_about_the_chords():
    """It is the same over any of them."""
    alone, both = ({r["beat"]: r["to"] for r in did(ensemble(SHUFFLE, seed=1, musicians={"bass": {"plan": MINOR}, "pad": {"follows": who}}), "goes along")}
                   for who in ({"bass": {"chords": 0.5}}, {"bass": {"chords": 0.5}, "melody": {"chords": 0.5}}))
    assert alone == both != {}


HEARD = {"a chord": ([(29, "pad", 11), (29, "pad", 2), (29, "pad", 6)], "Bm", 0.99), "one wrong note": ([(29, "pad", 9), (29, "pad", 1), (29, "pad", 5)], None, 0),
         "a wrong note later": ([(29, "pad", 9), (29, "pad", 1), (29, "pad", 4), (31, "pad", 9), (31, "pad", 1), (31, "pad", 5)], None, 0),
         "the bass": ([(28, "bass", 11)], "Bm", 0.5), "the bass and a chord": ([(28, "bass", 2), (29, "pad", 2), (29, "pad", 6), (29, "pad", 9)], "D", 0.95),
         "a soloist": ([(28, "you", 2), (28.5, "you", 6), (29, "you", 9), (29.5, "you", 2), (30, "you", 6)], "D", 0.6), "not yet": ([(28, "you", 2), (28.5, "you", 6)], None, 0),
         "another in the middle": ([(29, "pad", 9), (29, "pad", 1), (29, "pad", 4), (33, "pad", 11), (33, "pad", 2), (33, "pad", 6), (35, "pad", 11), (35, "pad", 2), (35, "pad", 6)], "Bm", 0.9, 33)}


@pytest.mark.parametrize("what", HEARD)
def test_which_chord_that_is(what):
    heard, name, sure, since = (*HEARD[what], 28)[:4]
    c = SHUFFLE["composition"]
    chords, expected = changes.Chords(SHUFFLE["provenance"]["state"], c), form.chord_at(c, 28)
    found = chords.other(expected, [], heard, {"pad": "chords", "bass": "bass", "you": "solo"})
    assert (found and found[0]["name"]) == name and (not found or found[1] == since and sure <= found[2] < 1)


def test_it_is_not_talked_out_of_a_chord_by_one_note():
    c = SHUFFLE["composition"]
    chords, expected, minor = changes.Chords(SHUFFLE["provenance"]["state"], c), form.chord_at(c, 28), [[28, form.chord_at(MINOR["composition"], 28)["pitches"]]]
    heard = [(beat, "pad", pitch) for beat in (29, 31, 33, 35) for pitch in (11, 2, 6)]
    for wrong in range(12):
        assert chords.other(expected, minor, [*heard, (37, "pad", 11), (37, "pad", 2), (37, "pad", wrong)], {"pad": "chords"}) is None, wrong


# Room for what others play

def filled(p, beat, more=5):
    """The melody has so many short notes more there, two to a beat, between its own."""
    return vary(p, interventions=[{"insert": {"part": "melody", "beat": beat + 0.25 + i / 2, "beats": 0.25, "midi": 76 - i % 5}} for i in range(more)])


def test_it_leaves_room_for_a_fill():
    fill, own = filled(SHUFFLE, 12), {"yields": {"melody": {"more": 2, "beats": 2}}}
    e = ensemble(SHUFFLE, seed=1, musicians={"melody": {"plan": fill}, "pad": own})
    room = did(e, "leaves room")
    assert [r["note"] for r in room] == ["pad:15"] and room[0]["for"] == "melody" and room[0]["more"] >= 2 and room[0]["who"] == "pad"
    assert [x for x in of(SHUFFLE, "pad") if x[0] != 15] == of(e, "pad"), "it had decided on what is on beat 13 before it could know, and plays on after it"
    assert not did(ensemble(SHUFFLE, seed=1, musicians={"melody": {}, "pad": own}), "leaves room"), "what it expects is no reason"
    softer = ensemble(SHUFFLE, seed=1, musicians={"melody": {"plan": fill}, "pad": {"yields": {"melody": {"more": 2, "softer": 6}}}})
    assert of(softer, "pad") == of(SHUFFLE, "pad") and did(softer, "leaves room")[0]["softer"] == 6
    loud = lambda p: {e["note"]: e["gain"] for e in p["events"] if e["note"].startswith("pad:")}
    for n in (n for n in softer["notes"] if n["part"] == "pad"):
        assert loud(softer)[n["id"]] / loud(SHUFFLE)[n["id"]] == pytest.approx(10 ** (-6 / 20) if n["beat"] == 15 else 1, abs=1e-4)
        assert n.get("because") == (["pad:leaves room:pad:15"] if n["beat"] == 15 else None) and n.get("dynamics", {}).get("room") == (-6 if n["beat"] == 15 else None)


def test_when_it_leaves_room_and_what_it_keeps():
    left = lambda notes, **how: [r["note"] for r in did(ensemble(SHUFFLE, seed=1, musicians={"melody": {"plan": filled(SHUFFLE, 12, notes)}, "pad": {"yields": {"melody": how}}}), "leaves room")]
    assert left(1, more=1) == ["pad:13"] and left(1, more=2) == [] and left(5, more=2) == ["pad:15"] and left(5, more=2, keeps=[15]) == []
    assert left(9, more=2, beats=4) != left(9, more=2, beats=1), "what is longer ago does not count"
    bars = ensemble(HOP, seed=1, musicians={"melody": {"plan": filled(HOP, 15.5, 9)}, "bass": {"yields": {"melody": {"more": 2, "keeps": "bar"}}}})
    assert of(bars, "bass") == of(HOP, "bass"), "it plays what is on the first beat of a bar however much the others play"
    m = musician(HOP, seed=1, plays="pad", knows={"you": 2}, yields={"you": 3})
    m.advance(100, [{"who": "you", "at": 15 * BEAT + i * 0.1} for i in range(6)])
    assert {r["note"] for r in did(m.record(), "leaves room")} == {"pad:17"}, "of somebody of whom nothing is known it expects nothing"


# Round and round

BAND = {part: {"waits": {"melody": {"most": 10, "after": 0.3, "at": "phrase", "meanwhile": "bar"}}} for part in ("pad", "bass")}


def test_they_go_round_until_the_soloist_comes():
    e = ensemble(HOP, seed=1, musicians={"melody": {"mishaps": [{"before": 16, "pause": 5}]}, **BAND})
    on = did(e, "goes on")
    assert [(r["who"], r["note"]) for r in on] == [("bass", "melody:16"), ("pad", "melody:16")] and [r["waited"] for r in on] == pytest.approx([4.7] * 2)
    for who in ("pad", "bass"):
        assert [(r["id"], r["at"]) for r in did(e, "goes round", who)] == [(f"{who}:goes round:16{again}", (20 + 4 * i) * BEAT - 0.15) for i, again in enumerate(("", ":again", ":again:2"))]
    again = [(n["id"], n["start"]) for n in e["notes"] if n["part"] == "bass" and 15 < n["beat"] < 21]
    assert [i for i, _ in again] == ["bass:16", "bass:16:replay", "bass:16:replay:2", "bass:16:replay:3", "bass:20"]
    assert [at for _, at in again[:4]] == pytest.approx([(16 + 4 * i) * BEAT for i in range(4)]), "in time, bar after bar"
    clocks = [e["musicians"][part]["clock"] for part in ("melody", "pad", "bass")]
    assert all(max(x) - min(x) < 1e-5 for x in [*zip(*clocks)][17:]) and clocks[0][16] == pytest.approx(16 * BEAT + 5), "and from there on they are together"
    assert not did(e, "leaves out") and of(e, "pad", 20) == of(HOP, "pad", 20) and e["duration"] == pytest.approx(HOP["duration"] + 5)


def test_how_long_they_go_round():
    gives = ensemble(HOP, seed=1, musicians={"melody": {"mishaps": [{"before": 16, "pause": 9}]}, "bass": {"waits": {"melody": {"most": 3, "at": "bar", "meanwhile": "bar"}}}})
    assert did(gives, "gives up")[0]["waited"] == pytest.approx(3) and [r["at"] < 9.1 for r in did(gives, "goes round")] == [True, True, False], "it waits again as soon as it has heard them again"
    clock, plays = gives["musicians"]["melody"]["clock"], {n["id"]: n["start"] for n in gives["notes"] if n["part"] == "bass"}
    assert plays["bass:20"] == pytest.approx((16 + 3 * 4) * BEAT), "it goes on at the end of the bar that it is in"
    assert plays["bass:20:replay"] == pytest.approx(clock[20]) and gives["musicians"]["bass"]["clock"][20:] == clock[20:], "and is where they are again from the next bar on"
    late = ensemble(HOP, seed=1, musicians={"melody": {"mishaps": [{"before": 16, "pause": 0.5}]}, **BAND})
    assert not did(late, "goes round") and did(late, "goes on"), "who comes before the bar is over is waited for, and no more"


# Something else from now on

def test_it_means_to_play_something_else_from_now_on():
    m, change = musician(HOP, seed=1, plays="melody"), {"interventions": {"insert": "bar:16", "at": 24}, "propagate": True}
    m.advance(7)
    did_ = m.vary(**change)
    assert did_["reactions"] == [{"at": 7, "who": "melody", "id": "melody:varies:1", "what": "varies", **change}] and did_["now"] == 7 and did_["notes"] == []
    assert m.plan.p == vary(HOP, **change)
    m.advance(100)
    longer, played = vary(HOP, **change), m.record()
    assert [(n["id"], n["start"], n["midi"]) for n in played["notes"]] == [(n["id"], n["start"], n["midi"]) for n in longer["notes"] if n["part"] == "melody"]
    assert played["musicians"]["melody"]["plan"] == longer["provenance"]["id"] and played["composition"] == HOP["composition"]
    assert all(n["because"] == ["melody:varies:1"] for n in played["notes"] if n["id"].endswith("@2")) and not any("because" in n for n in played["notes"] if n["beat"] < 23)
    with pytest.raises(Invalid, match="melody is on beat 47 already: until there its beats stay as they are"):
        m.vary(interventions={"insert": "bar:0", "at": 8})
    for other in ({"change": "melody", "voice": "Harmonica"}, {"articulation": {}}):
        with pytest.raises(Invalid, match="goes on on the same instrument"):
            musician(HOP, seed=1, plays="melody").vary(interventions=other)


def test_what_sounds_already_can_only_become_another_from_now_on():
    m = musician(vary(HOP, interventions={"change": "bass:16", "beats": 2}), seed=1, plays="bass")
    first = m.advance(16 * BEAT + 0.5)["events"][-1]
    (longer,) = m.vary(interventions={"change": "bass:16", "beats": 4})["events"]
    assert first["note"] == "bass:16" and longer["duration"] == pytest.approx(first["duration"] + 2 * 0.92 * BEAT, abs=0.1), "it is said once more"
    assert {**longer, "duration": first["duration"]} == {**first, "meant": first["duration"]}, "and what it was meant to be, for that gives it its shape"
    m = musician(HOP, seed=1, plays="bass")
    m.advance(16 * BEAT + 0.5)
    (shorter,) = m.vary(interventions={"change": "bass:16", "beats": 0.5})["events"]
    assert shorter["start"] == 16 * BEAT and shorter["start"] + shorter["duration"] >= 16 * BEAT + 0.5 and shorter["duration"] < first["duration"]
    m.vary(interventions={"omit": "bass:16"})
    m.advance(100)
    assert "bass:16" in {n["id"] for n in m.record()["notes"]}, "what was played cannot be left out any more"


HUMAN = {"steady": 0.3, "unsteady": 0.01, "hears": {"latency": 0.02, "jitter": 0.01, "misses": 0.05, "mishears": 0.05}}
KEEPS_TIME, ROUND = {"phase": 0.4, "tempo": 0.2, "beyond": 0.6}, {"melody": {"most": 6, "after": 0.3, "at": "phrase", "meanwhile": "bar"}}


@pytest.mark.parametrize("name", ["melody", "pad", "bass"])
@pytest.mark.parametrize("varies", [False, True])
def test_in_any_steps_it_is_the_same(name, varies):
    """With all of that, and when it is to play something else on the way as well."""
    other = vary(filled(SHUFFLE, 12), interventions=[{"change": "chord:28", "to": "Bm"}, {"change": "chord:16", "to": "Bm"}], propagate=True)
    musicians = {"melody": {**HUMAN, "plan": filled(SHUFFLE, 12), "follows": {"pad": {**KEEPS_TIME, "chords": 0.6}}, "mishaps": [{"before": 32, "pause": 3}]},
                 "pad": {**HUMAN, "plan": other, "follows": {"melody": KEEPS_TIME}, "waits": ROUND, "yields": {"melody": {"more": 2, "keeps": "phrase"}}},
                 "bass": {**HUMAN, "follows": {"pad": {**KEEPS_TIME, "chords": 0.6}}, "waits": ROUND, "yields": {"melody": {"more": 2, "softer": 9}}}}
    e = ensemble(SHUFFLE, seed=1, musicians=musicians)
    assert {"goes along", "goes round", "leaves room"} <= {r["what"] for r in e["reactions"]}
    own, others = [n for n in e["notes"] if n["part"] == name], [n for n in e["notes"] if n["part"] != name]
    plan, given = musicians[name].get("plan", SHUFFLE), {k: v for k, v in musicians[name].items() if k != "plan"}
    when = [(3.21, {"interventions": {"change": "chord:20", "to": "F#m"}, "propagate": True}), (9.5, {"interventions": {"insert": "bar:16", "at": 40}})] if varies else []
    whole, said = by_hand(plan, name, given, others, lambda: 1000, varies=when)
    rng = random.Random(4)
    pieces, piecewise = by_hand(plan, name, given, others, lambda: rng.uniform(0.001, 1), 0.1, rng, varies=when)
    layers = lambda p: [p[k] for k in ("notes", "events", "gestures", "reactions", "musicians")]
    assert layers(whole) == layers(pieces) and (varies or [n["start"] for n in own] == [n["start"] for n in whole["notes"]])
    heard = lambda events: {e["id"]: {k: v for k, v in e.items() if k != "cut"} for e in events}
    assert heard(piecewise.values()) == heard(whole["events"]) == heard(said.values())


def test_a_snapshot_knows_what_it_had_in_mind():
    m = musician(SHUFFLE, seed=1, plays="bass", follows={"pad": {"chords": 0.5}})
    m.advance(11, [n for n in MINOR["notes"] if n["part"] == "pad"])
    s = json_of(m.snapshot())
    on = musician(SHUFFLE, snapshot=s)
    assert on.plan.p == m.plan.p != SHUFFLE and [len(x.plans) for x in (m, on)] == [2, 2]
    with pytest.raises(Invalid, match="is by another version of the composer, 0123"):
        musician(SHUFFLE, snapshot={**s, "composer": "0123"})


# Its clock

def test_what_is_late_is_made_up_for_by_the_clock_that_says_so():
    """However fast it goes back to its own tempo: who makes up for all of the distance is exactly where the other is."""
    m, late = musician(WALK, seed=1, plays="melody", follows={"you": {"phase": 1, "tempo": 1}}, steady=1, limits=[0.1, 10]), random.Random(1)
    for beat in range(1, 40):
        at = 0.5 * beat + late.uniform(-0.2, 0.2)
        m.advance(at, [{"who": "you", "at": at, "beat": beat}])
        assert m.where(at) == pytest.approx(0.5 * beat, abs=1e-9)


# The account of it

def test_why_they_played_something_else():
    band = lambda sure: {"melody": {"plan": filled(SHUFFLE, 12)}, "pad": {"plan": MINOR, "yields": {"melody": 2}}, "bass": {"follows": {"pad": {"chords": sure}}}}
    e = ensemble(SHUFFLE, seed=1, musicians=band(0.5))
    why = compare(SHUFFLE, e)["notes"]["because"]
    assert all(why.values()), "nothing without a reason"
    assert why["bass:32"] == ["bass:goes along:chord:28"] and why["pad:15:0"] == ["pad:leaves room:pad:15"] and why["pad:29:0"] == why["melody:12.25:new"] == ["musicians"]
    of_ = trace(e, "bass:32")
    (r,) = of_["reactions"]["because"]
    assert r["to"] == "Bm" and trace(e, r["id"])["reaction"] == r and of_["composition"]["chord"]["name"] == "A"
    over = trace(e, "chord:28")
    assert {part: [x["name"] for x in its] for part, its in over["minds"].items()} == {"bass": ["A", "Bm"], "pad": ["Bm"]}
    own = next(n["chord"] for n in e["notes"] if n["id"] == "bass:32")
    assert own == "chord:30:new" and trace(e, own)["composition"] is None and trace(e, own)["seconds"] == [round(SHUFFLE["clock"][30], 6), round(SHUFFLE["clock"][44], 6)]
    assert not compare(e, ensemble(SHUFFLE, seed=1, musicians=band(0.6)))["notes"]["changed"]


def test_every_chord_that_was_played_over_can_be_found():
    """Also one that they had in mind the first time round, and not the second."""
    m = musician(SHUFFLE, seed=1, plays="pad", follows={"you": {"chords": 0.5}}, knows={"you": ["bass"]})
    m.advance(30.4 * 0.352941, [{"who": "you", "at": SHUFFLE["clock"][28], "midi": 47}])
    m.vary(interventions={"change": "chord:28", "to": "D"}, propagate=True)
    m.advance(100)
    p = m.record()
    for n in p["notes"]:
        assert trace(p, n["chord"])["performance"]
    assert [x["name"] for x in p["musicians"]["pad"]["chords"] if x["beat"] == 28] == ["D"]


@pytest.mark.parametrize("musicians, says", [
    ({"bass": {"follows": {"pad": {"chords": 0.2}}}}, "the chords of follows.pad is a number from 0.5 to 1"), ({"bass": {"follows": {"pad": {"chords": True}}}}, "the chords of follows.pad"),
    ({"pad": {"yields": {"drums": 2}}}, "pad yields drums, and there is nobody of that name"), ({"pad": {"yields": {"melody": {"most": 2}}}}, "yields.melody has no most"),
    ({"pad": {"yields": {"melody": {"more": 0}}}}, "the more of yields.melody is a number from 1 to 100"), ({"pad": {"yields": {"melody": {"keeps": "beat"}}}}, 'the keeps of yields.melody is "bar", "phrase" or a list'),
    ({"pad": {"yields": {"melody": {"keeps": [999]}}}}, "what pad keeps for melody"), ({"pad": {"yields": {"melody": {"softer": -3}}}}, "the softer of yields.melody"),
    ({"pad": {"waits": {"melody": {"meanwhile": "phrase"}}}}, 'the meanwhile of waits.melody is "bar"'), ({"pad": {"waits": {"melody": {"at": [999]}}}}, "where pad waits for melody")])
def test_what_makes_no_sense_is_said_in_words(musicians, says):
    with pytest.raises(Invalid) as e:
        ensemble(HOP, seed=1, musicians=musicians)
    assert says in str(e.value)
    (name, own), = musicians.items()
    if "drums" not in str(own):
        with pytest.raises(Invalid):
            musician(HOP, seed=1, plays=name, **own)
