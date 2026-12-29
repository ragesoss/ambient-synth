"""Musicians who hear each other (ambient/ensemble.py; ensemble.md)."""

import copy
import json
import math
import random

import pytest
from test_material import CROOKED, GRACE, SLIDES

from ambient import curves
from ambient.calls import App
from ambient.ensemble import ensemble, musician
from ambient.listening import Listening
from ambient.musician import Plan
from ambient.perform import compare, perform, trace, vary
from ambient.state import MOODS, Invalid
from ambient.voices import EVEN, fades
from turns import a_few

HOP = perform(MOODS["Solventless Hop"], seed=1, phrases=3)
BEAT = 0.375
LATE = {"bass": {"mishaps": [{"before": 16, "pause": 0.8}], "follows": {"melody": 0.3}}, "melody": {"waits": {"bass": 2}},
        "pad": {"follows": {"melody": {"phase": 0.3, "tempo": 0.1}}}}


def steady_state():
    s = copy.deepcopy(MOODS["Cognitive Surrender"])
    s["beat"]["bass"], s["shape"]["swing"] = "Walking", 0
    return s


# Two who play one note on each beat, half a second long
WALK = perform(steady_state(), seed=1, fidelity=1, parts=["melody", "bass"],
               tune={"key": "C", "tempo": 120, "notes": [[i, 1, 60 + i * 5 % 7] for i in range(64)], "chords": " | ".join(["C"] * 16)})


def json_of(x):
    return json.loads(json.dumps(x, allow_nan=False))


def starts(p, part):
    return {n["beat"]: n["start"] for n in p["notes"] if n["part"] == part}


def distance(p, a="melody", b="bass"):
    a, b = starts(p, a), starts(p, b)
    return {beat: b[beat] - a[beat] for beat in a if beat in b}


def did(p, what, who=None):
    return [r for r in p["reactions"] if r["what"] == what and who in (None, r["who"])]


# Who hears nobody, or takes no notice

PLANS = {
    "Solventless Hop": HOP,
    "Dawn": perform(MOODS["Dawn"], seed=2),
    "by hand, in no even time": perform(MOODS["Cognitive Surrender"], seed=3, phrases=3, tune=SLIDES, articulation={"vibrato": 0.2, "slide": {"leaves": -0.3}},
                                        timing={"tempo": [[0, 120], [20, 90]], "pauses": [{"before": 8, "seconds": 0.5}],
                                                "musicians": {"all": {"behind": 0.02, "jitter": 0.01, "hesitate": 0.1, "miss": 0.05}}}),
    "a bow": perform(MOODS["Mode Collapse"], seed=1, phrases=2, articulation={}, timing={"musicians": {"melody": {"hesitate": 0.2}}}),
    "crooked": perform(MOODS["Cognitive Surrender"], seed=1, tune=CROOKED)}


@pytest.mark.parametrize("name", PLANS)
def test_who_minds_nobody_plays_the_plan(name):
    """To the last digit; only when each note was decided on is said as well."""
    plan = PLANS[name]
    parts = {n["part"] for n in plan["notes"]}
    for musicians in ({part: {} for part in parts}, {part: {"hears": {"latency": 0.1}, "waits": {"most": 0}, "follows": 0, "reaction": 0.4} for part in parts},
                      {"all": {"plays": sorted(parts)}}, {"bass" if "bass" in parts else "pad": {}}):
        e = ensemble(plan, seed=1, musicians=musicians)
        assert [{k: v for k, v in n.items() if k != "decided"} for n in e["notes"]] == plan["notes"]
        assert [e[k] for k in ("composition", "clock", "gestures", "events", "voices", "duration")] == [plan[k] for k in ("composition", "clock", "gestures", "events", "voices", "duration")]
        reaction = {n["part"]: n["start"] - n["decided"] for n in e["notes"] if "decided" in n}
        assert all(x >= (0.15 if musicians.get(part) in ({}, None) else 0.4) - 1e-6 for part, x in reaction.items())
        assert compare(plan, e)["same"] and not [r for r in e["reactions"] if r["what"] not in ("hears", "waits", "gives up")]
        unknown = {r["note"] for r in e["reactions"] if r["what"] == "hears" and r["as"] is None}
        assert unknown <= ({"bass:8"} if name.startswith("by hand") else set()), "all is known, but for one that comes late after one that is left out"


def test_it_is_the_same_each_time():
    """And whatever order things are given in, and as JSON."""
    more = {"hears": {"latency": 0.03, "jitter": 0.02, "misses": 0.1, "mishears": 0.1}, "unsteady": 0.01}
    musicians = {name: {**own, **more} for name, own in LATE.items()}
    e = ensemble(HOP, seed=5, musicians=musicians)
    assert e == ensemble(json_of(HOP), seed="5", musicians=json_of(dict(reversed(musicians.items()))))
    assert e["notes"] != ensemble(HOP, seed=6, musicians=musicians)["notes"], "other dice"
    assert json_of(e) == e and e["composition"]["credit"] == HOP["composition"]["credit"]
    assert e["provenance"]["parent"] == HOP["provenance"]["id"] and e["provenance"]["options"]["ensemble"] == {"seed": "5", "musicians": musicians}
    assert len({r["id"] for r in e["reactions"]}) == len(e["reactions"]) and [r["at"] for r in e["reactions"]] == sorted(r["at"] for r in e["reactions"])


# The laws of two who follow each other: what each corrects is a share of how late it hears the other

@pytest.mark.parametrize("share", [0.1, 0.25, 0.5, 1, 1.5])
def test_one_who_follows_makes_up_for_a_share_of_it_on_each_beat(share):
    late = 0.1
    e = ensemble(WALK, seed=1, musicians={"melody": {"follows": {"bass": share}}, "bass": {"mishaps": [{"before": 8, "pause": late}]}})
    d = distance(e)
    assert d[7] == 0 and d[8] == pytest.approx(late)
    for beat in range(8, 14):
        assert d[beat + 1] == pytest.approx(d[beat] * (1 - share), abs=0.004 if share > 1 else 0.002)


@pytest.mark.parametrize("share, falls_apart", [(0.2, False), (0.4, False), (0.8, False), (1.2, True)])
def test_two_who_follow_each_other(share, falls_apart):
    """The distance becomes 1 - 2 x share times as large on each beat, once both hear it: with more than one each they never find each other."""
    own = {"follows": share, "reaction": 0.2}
    d = distance(ensemble(WALK, seed=1, musicians={"melody": own, "bass": {**own, "mishaps": [{"before": 8, "pause": 0.05}]}}))
    assert d[9] == pytest.approx(d[8] * (1 - share), abs=0.001), "who has just been late does not mind the other yet"
    for beat in range(9, 12):
        assert d[beat + 1] == pytest.approx(d[beat] * (1 - 2 * share), rel=0.15, abs=0.002)
    assert (abs(d[20]) > 0.05) == falls_apart


@pytest.mark.parametrize("latency, share", [(0.01, 0.5), (0.03, 0.5), (0.03, 0.2), (0.1, 0.3)])
def test_who_hears_the_other_late_slows_down(latency, share):
    """Each thinks that the other is late, by the latency, and makes up for a share of that on every beat; unless they allow for it."""
    long = lambda allows: (lambda c: (c[60] - c[40]) / 20)(ensemble(WALK, seed=1, musicians={
        part: {"follows": {"phase": share, "allows": allows}, "hears": {"latency": latency}} for part in ("melody", "bass")})["musicians"]["melody"]["clock"])
    assert long(0) == pytest.approx(0.5 + latency * share, abs=1e-5)
    assert long(latency) == pytest.approx(0.5, abs=1e-6)


def test_following_the_tempo():
    """One who only moves with the other stays behind one who has another tempo; one who takes over the tempo as well does not."""
    slower = {"bass": {"pace": 0.95}}
    phase, both, alone = (distance(ensemble(WALK, seed=1, musicians={**slower, "melody": {"follows": how}}))
                          for how in ({"bass": 0.3}, {"bass": {"phase": 0.3, "tempo": 0.1}}, None))
    beat = 0.5 / 0.95 - 0.5  # so much longer is each of its beats
    assert alone[60] == pytest.approx(60 * beat, abs=1e-5)
    assert phase[60] == pytest.approx(beat / 0.3, abs=1e-3)
    assert abs(both[60]) < 0.002


def test_a_tempo_of_ones_own():
    """What is `steady` goes back to it by that share on each beat."""
    m = musician(WALK, seed=1, plays="melody", follows={"you": {"tempo": 1}}, steady=0.5)
    m.advance(100, [{"who": "you", "at": 4.1, "beat": 8}])
    clock = m.record()["musicians"]["melody"]["clock"]
    longer = [math.log((b - a) / 0.5, 1.2) for a, b in zip(clock[8:], clock[9:16])]
    assert clock[8] == 4 and 0.5 < longer[1] < longer[0] < 1, "a beat became 1.2 times as long"
    assert all(b == pytest.approx(a / 2, abs=0.001) for a, b in zip(longer[2:], longer[3:]))
    unsteady = ensemble(WALK, seed=1, musicians={"melody": {"unsteady": 0.02}, "bass": {}})
    clock = unsteady["musicians"]["melody"]["clock"]
    off = [b - a - 0.5 for a, b in zip(clock, clock[1:])]
    assert 0.015 < (sum(x * x for x in off) / len(off)) ** 0.5 < 0.025 and max(map(abs, off)) <= 0.06 + 1e-6


# Waiting, and what goes wrong

def test_a_soloist_waits_for_the_bass():
    e = ensemble(HOP, seed=1, musicians=LATE)
    waits, on = did(e, "waits"), did(e, "goes on")
    assert [(r["who"], r["for"], r["note"]) for r in waits] == [("melody", "bass", "bass:16")] and on[0]["waited"] == pytest.approx(0.7)
    assert waits[0]["at"] == pytest.approx(16 * BEAT + 0.1) and on[0]["at"] == pytest.approx(16 * BEAT + 0.8)
    melody, bass = starts(e, "melody"), starts(e, "bass")
    assert bass[16] == pytest.approx(16 * BEAT + 0.8) and bass[16] == pytest.approx(did(e, "goes on")[0]["at"])
    assert melody[16] == 16 * BEAT, "it had decided on that already"
    assert melody[17] - bass[16] == pytest.approx(BEAT), "and from there on it goes with the bass"
    held = next(x for x in e["events"] if x["note"] == "melody:16")
    pad = [r for r in did(e, "hears", "pad") if r.get("pace") and r["late"] > 0.3]
    assert pad and pad[0]["pace"] < 1, "who follows the soloist takes that for a slower tempo"
    assert held["start"] + held["duration"] > 0 and e["musicians"]["melody"]["clock"][17] == pytest.approx(melody[17])


def test_how_long_and_where_it_waits():
    late = lambda pause, **waits: ensemble(HOP, seed=1, musicians={"bass": {"mishaps": [{"before": 16, "pause": pause}]}, "melody": {"waits": {"bass": waits}}})
    gives = late(5, most=0.5)
    assert did(gives, "gives up")[0]["waited"] == pytest.approx(0.5) and not did(gives, "goes on")
    first, second = did(gives, "waits")[:2]
    assert first["at"] == pytest.approx(16 * BEAT + 0.1) and second["at"] >= 16 * BEAT + 5, "it does not wait again until it has heard them again"
    assert not did(late(0.05), "waits") and did(late(0.05, after=0.02), "waits")
    assert did(late(0.8, at="bar"), "waits") and did(late(0.8, at=[16]), "waits") and did(late(0.8, at="phrase"), "waits")
    assert not did(late(0.8, at=[8]), "waits") and {r["note"] for r in did(late(0.8, at=[8, 24]), "waits")} == {"bass:24"}


def test_who_loses_the_place_finds_it_again():
    """They go on somewhere else; and if they hear that they are far off, they go to where the others are."""
    lost = {"before": 20, "to": 8}
    e = ensemble(HOP, seed=1, musicians={"melody": {"mishaps": [lost], "follows": {"bass": {"phase": 0.2, "beyond": 0.5}}}})
    again = [n for n in e["notes"] if n["id"].endswith(":replay")]
    assert did(e, "mishap") == [{"id": "melody:mishap:1", "at": did(e, "mishap")[0]["at"], "who": "melody", "what": "mishap", "before": "20", "to": "8"}]
    assert again and again[0]["id"] == "melody:8:replay" and again[0]["start"] == pytest.approx(20 * BEAT)
    back = [r for r in did(e, "hears", "melody") if abs(r.get("moves", 0)) > 1]
    assert len(back) == 1 and back[0]["at"] < 20 * BEAT + 2, "soon"
    assert len(did(e, "leaves out")) < 3, "what it goes past on its way back is not left out"
    own = starts(HOP, "melody")
    assert all(abs(n["start"] - own[n["beat"]]) < 0.02 for n in e["notes"] if n["part"] == "melody" and n["decided"] > back[0]["at"])
    forth = ensemble(HOP, seed=1, musicians={"melody": {"mishaps": [{"before": 8, "to": 25}]}})
    ids = [n["id"] for n in forth["notes"] if n["part"] == "melody"]
    assert not {"melody:8", "melody:16"} & {*ids} and starts(forth, "melody")[25] == pytest.approx(8 * BEAT)
    assert forth["musicians"]["melody"]["clock"][25] == pytest.approx(8 * BEAT) and None not in forth["musicians"]["melody"]["clock"]


def test_what_is_due_already_is_left_out():
    e = ensemble(HOP, seed=1, musicians={"melody": {"follows": {"bass": 1}}, "bass": {"mishaps": [{"before": 16, "to": 20}]}})
    out = did(e, "leaves out", "melody")
    notes = [n["start"] for n in e["notes"] if n["part"] == "melody"]
    assert out and all(r["note"] not in {n["id"] for n in e["notes"]} for r in out)
    assert notes == sorted(notes) and all(b - a > 0.0199 for a, b in zip(notes, notes[1:]))


def test_another_plan_in_mind():
    """The bass knows the tune with another chord, and with a bar that the others do not have."""
    other = vary(HOP, interventions={"change": "chord:16", "to": "Dm"})
    e = ensemble(HOP, seed=1, musicians={"bass": {"plan": other}, "melody": {}})
    of = lambda p: [n["midi"] for n in p["notes"] if n["part"] == "bass"]
    assert of(e) == of(other) != of(HOP) and e["musicians"]["bass"]["plan"] == other["provenance"]["id"]
    longer = vary(HOP, interventions={"insert": "bar:0", "at": 16})
    e = ensemble(HOP, seed=1, musicians={"bass": {"plan": longer}, "melody": {}})
    clock = e["musicians"]["bass"]["clock"]
    assert clock[15] == pytest.approx(15 * BEAT) and clock[16] == pytest.approx(16 * BEAT + 4 * BEAT) and len(clock) == len(HOP["clock"])


# What it goes by is what it has heard until then

def test_nothing_hangs_on_what_is_not_heard_yet():
    """A note that comes 0.8 seconds late changes nothing that sounds sooner than it can have been heard and answered."""
    more = {"hears": {"latency": 0.07}, "reaction": 0.12, "follows": {"phase": 0.5, "tempo": 0.3}}
    a, b = (ensemble(HOP, seed=1, musicians={"bass": {**more, "mishaps": [{"before": 16, "pause": pause}]}, "melody": more, "pad": more}) for pause in (0, 0.8))
    first = compare(a, b)["first"]
    assert first["start"] >= 16 * BEAT and first["events"][0].startswith("bass")
    changed = [n["start"] for n, m in zip(a["notes"], b["notes"]) if n["part"] != "bass" and n["start"] != m["start"]]
    assert min(changed) >= 16 * BEAT + 0.07 + 0.12


def test_who_is_not_followed_is_heard_and_changes_nothing():
    alone = ensemble(HOP, seed=1, musicians={"melody": {"steady": 0.3, "unsteady": 0.01}})
    e = ensemble(HOP, seed=1, musicians={"melody": {"steady": 0.3, "unsteady": 0.01}, "bass": {"unsteady": 0.05}})
    of = lambda p: [n for n in p["notes"] if n["part"] == "melody"]
    assert of(alone) == of(e) and did(e, "hears", "melody")


def by_hand(plan, name, own, others, step, snapshots=0.0, rng=random.Random(1), varies=()):
    """One of them played with by another program, that tells it what the others play a moment before it advances it over that. `varies`: when it
    is to mean something else from then on, and what."""
    m, said, i, varies = musician(plan, seed=1, plays=name, **own), {}, 0, list(varies)
    while varies or not (m.next is None and i == len(others)):
        until, before = min([m.now + step(), *(at for at, _ in varies[:1])]), m.now
        while i < len(others) and others[i]["start"] <= until:
            m.observe(others[i])
            i += 1
        events = m.advance(until)["events"]
        if varies and varies[0][0] == until:
            events += [e | {"now": until} for e in m.vary(**varies.pop(0)[1])["events"]]
        for e in events:
            before = e.pop("now", before)
            if e.get("gone"):
                assert said.pop(e["id"])["start"] >= before
            else:
                old = said.get(e["id"])
                assert e["start"] >= before if old is None else as_it_was(old, e, before), (before, old, e)
                said[e["id"]] = e
        if rng.random() < snapshots:
            m = musician(plan, snapshot=json_of(m.snapshot()))
    return m.record(), said


def as_it_was(a, b, until):
    """Whether a single note sounds the same until a moment, and only from then on like another."""
    over = until - a["start"]
    if over <= 0:
        return b["start"] == a["start"] or b["start"] >= until
    if any(a.get(k) != b.get(k) for k in ("start", "voice", "attack", "pan", "seed", "string", "open", "pick")):
        return False
    if a["duration"] != b["duration"] and min(e["duration"] - fades(e) for e in (a, b)) < over - 1e-5:
        return False  # it had begun to fade out
    if a["voice"] not in EVEN and a.get("meant", a["duration"]) != b.get("meant", b["duration"]):
        return False  # it would have another shape
    for k in ("frequency", "gain", "brightness"):
        x, y = (curves.points(e, k) if k in e else [(0, 1)] for e in (a, b))
        if any(abs(curves.value(x, over * i / 50) - curves.value(y, over * i / 50)) > 1e-4 * abs(curves.value(x, over * i / 50)) for i in range(50)):
            return False
    x, y = ([[*v[:4], min(v[4], over)] for v in curves.vibratos(e) if v[2] < over] for e in (a, b))
    return len(x) == len(y) and all(v[:4] == w[:4] and abs(v[4] - w[4]) < 1e-5 for v, w in zip(x, y))


@pytest.mark.parametrize("name", ["melody", "pad", "bass"])
@a_few("which", ["Solventless Hop", "by hand, in no even time", "a bow"], 1)
def test_one_by_one_and_in_any_steps_it_is_the_same(name, which):
    """In steps of any length, from snapshot to snapshot, and what it says of a moment that is over never changes."""
    plan, parts = PLANS[which], ("melody", "pad", "bass")
    follows = {"follows": {"phase": 0.4, "tempo": 0.2, "beyond": 0.6}, "steady": 0.1, "unsteady": 0.01, "hears": {"latency": 0.02, "jitter": 0.01, "misses": 0.05}, "waits": {"most": 1, "at": "bar"}}
    musicians = {part: follows for part in parts} | {"pad": {**follows, "mishaps": [{"before": 9, "pause": 0.7}, {"before": 20, "to": 12}]}}
    e = ensemble(plan, seed=1, musicians=musicians)
    own, others = [n for n in e["notes"] if n["part"] == name], [n for n in e["notes"] if n["part"] != name]
    whole, said = by_hand(plan, name, musicians[name], others, lambda: 1000)
    rng = random.Random(4)
    pieces, piecewise = by_hand(plan, name, musicians[name], others, lambda: rng.uniform(0.001, 1), 0.1, rng)
    of = lambda p: [p[k] for k in ("notes", "events", "gestures", "reactions", "musicians")]
    assert of(whole) == of(pieces) and own == whole["notes"]
    heard = lambda events: {e["id"]: {k: v for k, v in e.items() if k != "cut"} for e in events}
    assert heard(piecewise.values()) == heard(whole["events"]) == heard(said.values())
    assert [r for r in e["reactions"] if r["who"] == name] == whole["reactions"]


def test_what_sounds_while_they_wait():
    """They know until when they would wait: so a note that they hold is told once more as they stop, and once more as they go on. It keeps the shape
    of the length that it was meant to have, and they let go of it before it fades out."""
    own, at = {"seed": 1, "plays": "bass", "waits": {"you": {"most": 3, "after": 0.1, "at": "bar"}}, "knows": {"you": 1}}, [0.5 * beat for beat in range(8)]
    m, told, t = musician(WALK, **own), [], 0.0
    while t < 9:
        m.observe([{"who": "you", "at": x} for x in [*at, 6.0] if t <= x < t + 0.01])
        t = round(t + 0.01, 6)
        told += [(t, e) for e in m.advance(t)["events"] if e["id"] == "bass:8"]
    planned = next(e for e in WALK["events"] if e["id"] == "bass:8")
    (_, first), (stops, waiting), (goes, last) = told
    assert first == planned and [stops, goes] == pytest.approx([4.1, 6.0], abs=0.011)
    assert waiting["duration"] == pytest.approx(planned["duration"] + 3) and waiting["meant"] == last["meant"] == planned["duration"]
    assert last["duration"] == pytest.approx(planned["duration"] + 2) and last["start"] + last["duration"] - fades(last) > goes
    m = musician(WALK, **own)
    m.observe([{"who": "you", "at": x} for x in at])
    m.advance(100)
    assert next(e for e in m.record()["events"] if e["id"] == "bass:8") == waiting, "and if nobody comes that is how long it was"


def test_a_string_rings_until_it_is_picked_again():
    """Whoever plays it has not decided on that yet when they pick it: so it is said to ring for as long as it can, and what it was meant to do."""
    m, planned = musician(WALK, seed=1, plays="melody"), {e["id"]: e["duration"] for e in WALK["events"]}
    first = {}
    while not m.ended():
        for e in m.advance(m.now + 0.05)["events"]:
            first.setdefault(e["id"], e)
    assert first["melody:8"]["duration"] == 4 and all(e.get("meant", e["duration"]) == pytest.approx(planned[i]) for i, e in first.items())
    assert {e["id"]: e["duration"] for e in m.record()["events"] if e["part"] == "melody"} == {i: planned[i] for i in first}


def test_somebody_who_reacts_at_once_does_so_after_a_moment():
    """What it does can change the sound from a little before on, as that is made in blocks: nobody is to have heard it by then."""
    m = musician(HOP, seed=1, plays="melody", reaction=0)
    assert {round(n["start"] - n["decided"], 6) for n in m.advance(5)["notes"]} == {0.008}


def test_whoever_is_called_like_an_option():
    """What is said of somebody by name is about them, though `chords` and `tempo` are options as well."""
    m = musician(HOP, seed=1, plays="melody", knows={"chords": ["pad"], "tempo": 1}, follows={"chords": 0.3, "tempo": {"phase": 0.1}}, waits={"chords": 1.5})
    assert [(who, m.follows[who]["phase"]) for who in ("chords", "tempo")] == [("chords", 0.3), ("tempo", 0.1)] and m.waits["chords"]["most"] == 1.5
    m = musician(HOP, seed=1, plays="melody", knows={"chords": ["pad"]}, follows={"tempo": 0.2, "phase": 0.3})
    assert (m.follows["chords"]["tempo"], m.follows["chords"]["phase"], m.follows["chords"]["chords"]) == (0.2, 0.3, None), "and else it is for all"


def test_all_of_them_by_hand():
    """Each told what the others say, in steps no longer than they take to react: that is what an ensemble is."""
    more = {"hears": {"latency": 0.01, "jitter": 0.01}, "unsteady": 0.01, "reaction": 0.1}
    musicians = {name: {**own, **more} for name, own in LATE.items()} | {"bass": {**LATE["bass"], **more, "seed": 9}}
    band, t = [musician(HOP, **{"seed": 1, "plays": name, **own}) for name, own in musicians.items()], -1
    while any(m.next is not None for m in band):
        t += 0.1
        said = [n for m in band for n in m.advance(max(t, m.now))["notes"]]
        for m in band:
            m.observe(said)
    e, record = ensemble(HOP, seed=1, musicians=musicians), band[1].record([band[0], band[2]])
    parts = lambda p, layer: [x for x in p[layer] if x["part"] in musicians]
    assert parts(e, "notes") == record["notes"] and parts(e, "events") == record["events"] and e["reactions"] == record["reactions"]
    assert {k: v["clock"] for k, v in e["musicians"].items() if k in musicians} == {k: v["clock"] for k, v in record["musicians"].items()}
    assert record["provenance"]["options"]["ensemble"]["musicians"]["bass"]["seed"] == "9"
    with pytest.raises(Invalid, match="recorded together have the same name, bass"):
        band[0].record([band[0]])
    assert starts(ensemble(HOP, seed=1, musicians={**musicians, "bass": {**musicians["bass"], "seed": 8}}), "bass") != starts(e, "bass"), "dice of its own"


# For another program

def test_a_program_that_plays_along():
    """It knows nothing of names or plans: it says when it plays, and the musician goes with it."""
    m, t, clicks, notes = musician(HOP, seed=1, plays="melody", follows={"you": {"phase": 0.4, "tempo": 0.2}}, knows={"you": 1}), 0.0, [i * 0.42 for i in range(60)], []
    while not m.ended():
        t += 0.05
        m.observe([{"who": "you", "at": at} for at in clicks if t - 0.05 < at <= t])
        notes += m.advance(t)["notes"]
    on = [(n["start"], n["beat"]) for n in notes if n["beat"] % 1 == 0 and 24 < n["beat"] < 58]
    assert max(abs(at - 0.42 * beat) for at, beat in on) < 0.02, "12 percent slower than it had in mind"
    told = musician(HOP, seed=1, plays="melody", follows={"you": 1}, reaction=0)
    told.observe({"who": "you", "at": 1.0, "beat": 2})
    assert told.advance(1.2)["reactions"][0] == {"at": 1.0, "id": "melody:hears:you:1", "who": "melody", "what": "hears", "from": "you", "as": "beat:2", "sure": 1, "late": 0.25, "moves": 0.25}


def test_from_a_snapshot_on_otherwise():
    m = musician(WALK, seed=1, plays="melody")
    m.advance(5.25)
    faster, stops = musician(WALK, snapshot=m.snapshot(), pace=2), musician(WALK, snapshot=m.snapshot(), mishaps=[{"before": 4, "pause": 9}, {"before": 20, "pause": 1}])
    for x in (m, faster, stops):
        x.advance(100)
    same, fast, late = (starts(x.record(), "melody") for x in (m, faster, stops))
    assert same[40] == 20 and [fast[i] - same[i] for i in (5, 10)] == [0, 0]
    assert fast[40] == pytest.approx(5.25 + (20 - 5.25) / 2) and [late[i] - same[i] for i in (10, 19, 20, 40)] == pytest.approx([0, 0, 1, 1])
    with pytest.raises(Invalid, match="plays cannot be otherwise from a snapshot on"):
        musician(WALK, snapshot=m.snapshot(), plays="bass")
    with pytest.raises(Invalid, match="is of one who plays from the plan"):
        musician(HOP, snapshot=m.snapshot())


def test_the_calls_of_a_page():
    """As web/ensemble.js makes them: the musicians stay with who answers, by their number."""
    app = App()
    ask = lambda *call: json.loads(app.answer(json.dumps(call)))
    is_ = ask("musician", [1, HOP], {"seed": 1, "plays": "melody", "follows": {"you": 0.5}, "pace": None})["answer"]
    assert is_ == {"name": "melody", "plays": ["melody"], "now": -0.15, "next": -0.15, "ended": False}
    there = musician(HOP, seed=1, plays="melody", follows={"you": 0.5})
    heard = [{"who": "you", "at": 0.4}, {"who": "you", "at": 0.8, "midi": 60}]
    assert ask("advance", [1, 1.5, heard], {})["answer"] == json_of(there.advance(1.5, heard))
    assert ask("snapshot", [1, []], {})["answer"] == json_of(there.snapshot()) and ask("record", [1, []], {})["answer"] == there.record()
    assert "it does not go back" in ask("advance", [1, 1, []], {})["error"] and "who is a name" in ask("advance", [1, 2, [{"who": 3, "at": 1}]], {})["error"]
    assert ask("musician", [2, HOP], {"snapshot": json_of(there.snapshot())})["answer"]["now"] == 1.5
    other = {"interventions": {"change": "melody:8", "midi": 60}}
    assert ask("changes", [1, []], other)["answer"] == json_of(there.vary(**other))
    assert ask("plan", [1], {})["answer"] == there.plan.p == vary(HOP, **other) != HOP == ask("plan", [2], {})["answer"]
    assert "vary has no option 'midi'" in ask("changes", [1, []], {"midi": 60})["error"] and "vary needs interventions" in ask("changes", [1, []], {})["error"]
    ask("leaves", [1], {})
    assert "not there any more" in ask("record", [2, [1]], {})["error"] and ask("record", [2, []], {})["answer"]["notes"] == there.record()["notes"]
    assert ask("ensemble", [HOP], {"seed": 1, "musicians": LATE, "until": None})["answer"] == ensemble(HOP, seed=1, musicians=LATE)
    assert "musician has no option" in ask("musician", [3, HOP], {"seed": 1, "plays": "melody", "tempo": 3})["error"]


# What it takes for what

def heard_by(ear, notes, here=lambda n: n["at"]):
    return [ear.takes(at, midi, where, 1.0)[0] for at, midi, where in notes]


def test_a_listener_follows_the_tune():
    """With notes missing, added, wrong or late, it is soon right again."""
    plan = Plan(HOP)
    line = plan.expected(["melody"])
    pitch = {a["beat"]: next(iter(sorted(a["pitches"]))) for a in line}
    at = lambda late=0, notes=range(20, 40), wrong=(), out=(): [(line[i]["at"] + late, pitch[line[i]["beat"]] + (1 if i in wrong else 0), line[i]["at"]) for i in notes if i not in out]
    fresh = lambda: (lambda ear: (heard_by(ear, [(line[i]["at"], pitch[line[i]["beat"]], line[i]["at"]) for i in range(20)]), ear)[1])(Listening(line))
    assert heard_by(fresh(), at()) == [*range(20, 40)]
    assert heard_by(fresh(), at(0.8)) == [*range(20, 40)], "late by two beats"
    assert heard_by(fresh(), at(wrong={25}))[6:] == [*range(26, 40)]
    assert heard_by(fresh(), at(out={22, 23})) == [i for i in range(20, 40) if i not in (22, 23)]
    assert heard_by(fresh(), at(out={25, 26}))[5:9] == [25, 26, 29, 30], "the next two have the pitches of those left out: only the third says which they were"
    extra = at()
    extra.insert(5, ((extra[4][0] + extra[5][0]) / 2, 61.0, extra[4][2]))
    assert heard_by(fresh(), extra)[6:] == [*range(25, 40)]
    far = [(line[i]["at"] - line[36]["at"] + line[20]["at"], pitch[line[i]["beat"]], line[i]["at"] - line[36]["at"] + line[20]["at"]) for i in range(36, 56)]
    assert heard_by(fresh(), far)[11:] == [*range(47, 56)], "they went on somewhere else"


def test_no_note_is_mistaken_when_nothing_goes_wrong():
    for p in (p for p in PLANS.values() if not any(n.get("missed") for n in p["notes"])):
        parts = {n["part"] for n in p["notes"]}
        e = ensemble(p, seed=1, musicians={part: {} for part in parts})
        beat = {n["id"]: n["beat"] for n in e["notes"]}
        place = {name: i for i, name in enumerate(e["composition"]["beats"])}
        for r in did(e, "hears"):
            if r["as"] is not None:
                where, _, time_ = r["as"].split(":", 1)[1].partition("@")
                whole, _, within = where.partition(".")
                assert place[whole + (f"@{time_}" if time_ else "")] + float(f"0.{within or 0}") == pytest.approx(beat[r["note"]], abs=0.01)


# The account of it

def test_why_a_note_came_when_it_did():
    a = ensemble(HOP, seed=1, musicians=LATE)
    b = ensemble(HOP, seed=1, musicians={**LATE, "pad": {"follows": {"melody": {"phase": 0.3, "tempo": 0.5}}}})
    found = compare(a, b)
    assert {tuple(x) for x in found["notes"]["because"].values()} == {("musicians",)}
    first = min((r for r in b["reactions"] if r["id"] in {x["id"] for x in found["reactions"]["changed"]}), key=lambda r: r["at"])
    assert first["who"] == "pad" and first["from"] == "melody", "where the two part"
    assert not found["decisions"]["changed"] and not found["notes"]["added"]
    plan = compare(HOP, a)
    assert plan["reactions"]["added"] and {"musicians"} == {x for why in plan["notes"]["because"].values() for x in why}
    n = next(n for n in a["notes"] if n["part"] == "pad" and n["start"] > 16 * BEAT + 1)
    of = trace(a, n["id"])
    assert of["performance"] == n and of["reactions"]["since"] and all(r["who"] == "pad" and r["at"] <= n["decided"] for r in of["reactions"]["since"])
    assert {r["who"] for r in of["reactions"]["to"]} == {"melody", "bass"} and all(r["note"] == n["id"] for r in of["reactions"]["to"])
    r = of["reactions"]["since"][-1]
    assert trace(a, r["id"])["reaction"] == r and n in trace(a, r["id"])["next"] and trace(a, r["id"])["note"]["id"] == r["note"]
    assert trace(a)["performance"]["reactions"] == a["reactions"]
    with pytest.raises(Invalid, match="musicians who heard each other played this"):
        vary(a, interventions={"omit": "melody:4"})
    with pytest.raises(Invalid, match="a plan is what perform"):
        ensemble(a, seed=1, musicians={"melody": {}})


def test_until_and_what_is_not_played():
    e = ensemble(HOP, seed=1, musicians={"melody": {}, "bass": {}}, until=5)
    assert e["musicians"]["melody"]["ended"] is False and e["musicians"]["melody"]["clock"][20] is None and e["musicians"]["melody"]["clock"][12] == 12 * BEAT
    assert {n["part"] for n in e["notes"] if n["start"] > 5.2} == {"pad"}, "nobody plays that: it is as in the plan"
    assert all(n["decided"] <= 5 for n in e["notes"] if "decided" in n) and e["duration"] == HOP["duration"]


@pytest.mark.parametrize("musicians, says", [
    (None, "musicians is an object"), ({}, "musicians is an object"), ({"melody": 3}, "what melody goes by is an object"),
    ({"harp": {}}, 'there is no part "harp"'), ({"melody": {"tempo": 3}}, "melody has no option tempo"),
    ({"a": {"plays": "melody"}, "b": {"plays": ["bass", "melody"]}}, "a and b play the melody, both of them"),
    ({"melody": {"plays": "bass"}}, "melody is the name of a part of the plan that nobody plays"),
    ({"melody": {"follows": {"drums": 0.3}}}, "melody follows drums, and there is nobody of that name: there are pad, bass"),
    ({"melody": {"follows": {"bass": 3}}}, "the phase of follows.bass is a number from 0 to 2"),
    ({"melody": {"follows": "bass"}}, "follows.all is an object with phase"), ({"melody": {"follows": {"bass": {"speed": 1}}}}, "follows.bass has no speed"),
    ({"melody": {"hears": {"latency": -1}}}, "the latency of hears.all"), ({"melody": {"hears": {"place": 1}}}, "the place of hears.all"),
    ({"melody": {"waits": {"bass": {"at": "beat"}}}}, 'the at of waits.bass is "bar", "phrase" or a list of beats'),
    ({"melody": {"waits": {"bass": 1}, "knows": {"bass": 2}}}, "melody does not know what bass plays, and cannot wait for every note of it"),
    ({"melody": {"mishaps": [{"before": 16}]}}, "a mishap is"), ({"melody": {"mishaps": [{"before": 400, "pause": 1}]}}, "the before of a mishap"),
    ({"melody": {"limits": 2}}, "limits is"), ({"melody": {"steady": 2}}, "steady is a number from 0 to 1"), ({"melody": {"knows": 2}}, "knows is an object"),
    ({"drums": {}}, "drums plays the drums, and there is none in the plan")])
def test_what_makes_no_sense_is_said_in_words(musicians, says):
    with pytest.raises(Invalid) as e:
        ensemble(HOP, seed=1, musicians=musicians)
    assert says in str(e.value)


@pytest.mark.parametrize("heard", [3, {"at": 1}, {"who": "you"}, {"who": 3, "at": 1}, {"who": "you", "at": "now"}, {"who": "you", "at": 1, "midi": 200}, {"who": "you", "at": 1, "beat": 999}])
def test_none_of_what_makes_no_sense_is_heard(heard):
    m = musician(HOP, seed=1, plays="melody", follows=0.5)
    with pytest.raises(Invalid):
        m.advance(1, [{"who": "you", "at": 0.1}, heard])
    assert m.now == -0.15 and not m.coming and m.advance(1)["reactions"] == []
