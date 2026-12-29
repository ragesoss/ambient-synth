"""Time in performances (ambient/timing.py)."""

import collections
import json
import math
import random
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest  # noqa: E402
from test_perform import SOLVENTLESS, TUNES, but, changed, edited, named, some, whole  # noqa: E402

from ambient.perform import compare, perform, trace, vary  # noqa: E402
from ambient.state import MOODS, Invalid  # noqa: E402
from ambient.timing import Time  # noqa: E402
from turns import a_few  # noqa: E402

HOP = MOODS["Solventless Hop"]
BEAT_S = 0.375  # of Solventless Hop
WHEN = ("start", "timing", "dynamics", "missed")


def timed(timing, **options):
    return perform(HOP, **{"seed": 42, "timing": timing, **options})


def melody(timing, **options):
    """The melody's notes, and the performance."""
    p = timed({"musicians": {"melody": timing}}, **options)
    return [n for n in p["notes"] if n["part"] == "melody"], p


def in_time(p):
    """What is true of any performance, whatever its timing."""
    whole(p)
    time, sounding = Time.given(p), {e["note"] for e in p["events"]}
    assert time.clock() == p["clock"] and all(b > a for a, b in zip(p["clock"], p["clock"][1:]))
    first = collections.defaultdict(dict)
    for n in p["notes"]:
        assert n["start"] == pytest.approx(time.at(n["beat"]) + sum(n["timing"].values()), abs=1e-5) and (n["id"] in sounding) != ("missed" in n), n
        if "missed" not in n:
            first[n["part"]][n["beat"]] = min(n["start"], first[n["part"]].get(n["beat"], 1e9))
    for part, starts in first.items():
        at = [starts[b] for b in sorted(starts)]
        assert at == sorted(at), part


# The clock

def test_the_notes_are_the_same_whatever_the_timing():
    specs = ({"tempo": 90}, {"clock": [i / 3 for i in range(80)]}, {"rubato": 0.1, "seed": 3, "musicians": {"all": {"drift": 0.02, "jitter": 0.01, "touch": 2, "hesitate": 0.1, "miss": 0.1}}})
    for name in ("Solventless Hop", "Cognitive Surrender", "Dawn", "Techno"):
        p = perform(MOODS[name], seed=1, phrases=2)
        for spec in specs:
            q = perform(MOODS[name], seed=1, phrases=2, timing=spec)
            in_time(q)
            a, b = ({n["id"]: but(n, *WHEN) for n in x["notes"]} for x in (p, q))
            assert a == b and q["composition"] == p["composition"]
            assert but(edited(p, {"timing": spec}), "provenance") == but(q, "provenance")  # and it makes no difference when it is asked for
            back = edited(q, {"timing": None})
            assert but(back, "provenance") == but(p, "provenance") and compare(p, back)["same"]


def test_a_tempo_a_ramp_and_a_jump():
    assert timed({"tempo": 120})["clock"][:3] == [0, 0.5, 1] and timed({"pace": 0.5})["clock"][:3] == [0, 0.75, 1.5]
    p = timed({"tempo": [[0, 160], [16, 160], [32, 80], [32, 240]]})
    clock, steps = p["clock"], 20000
    assert clock[16] == 6 and clock[33] - clock[32] == pytest.approx(0.25, abs=1e-5) == clock[72] - clock[71]
    slowing = sum(60 / (160 - 80 * (i + 0.5) / steps) for i in range(steps)) * 16 / steps
    assert clock[32] - clock[16] == pytest.approx(slowing, abs=1e-4)
    held = named(p["events"])
    assert held["bass:28"]["duration"] > 1.5 * held["bass:12"]["duration"] and p["timing"]["tempo"][31:33] == [[85, 80], [240, 240]]
    # the clock of a recording
    q = timed({"clock": [0.5, 1, 1.4, 2]})
    assert q["clock"][:6] == pytest.approx([0.5, 1, 1.4, 2, 2.6, 3.2], abs=1e-5) and named(q["notes"])["melody:0"]["start"] == 0.5


def test_phrases_slow_down():
    p = timed({"phrases": {"slowing": 0.2, "over": 4}})
    long = [b - a for a, b in zip(p["clock"], p["clock"][1:])]
    for x in p["composition"]["phrases"]:
        end = x["beat"] + x["beats"]
        assert all(s == pytest.approx(BEAT_S, abs=2e-6) for s in long[x["beat"]:end - 4])
        assert long[end - 4:end] == sorted(long[end - 4:end]) and long[end - 1] == pytest.approx(BEAT_S / 0.825, rel=0.001)
    arch = timed({"phrases": {"arch": 0.2}})["clock"]
    assert arch[1] - arch[0] == pytest.approx(arch[16] - arch[15], abs=1e-5) and arch[1] - arch[0] > 1.1 * (arch[8] - arch[7])


def test_a_pause():
    p, q, held = SOLVENTLESS, timed({"pauses": [{"before": 32, "seconds": 0.5}]}), timed({"pauses": [{"before": 32, "seconds": 0.5, "held": True}]})
    assert compare(p, q)["moved"] == [{"from": "32", "beats": 0, "seconds": 0.5}] and not any(compare(p, q)["notes"].values())
    a, b, c = (named(x["events"]) for x in (p, q, held))
    for i, e in a.items():
        assert b[i]["start"] == pytest.approx(e["start"] + (0.5 if named(p["notes"])[e["note"]]["beat"] >= 32 else 0), abs=2e-6)
    longer = lambda x: {i for i in a if x[i]["duration"] > a[i]["duration"] + 0.1}
    ends = lambda i: named(p["notes"])[a[i]["note"]]["beat"] + named(p["notes"])[a[i]["note"]]["beats"]
    assert not longer(b) and longer(c) and all(ends(i) == 32 for i in longer(c))
    assert timed({"pauses": [{"before": 0, "seconds": 1}], "musicians": {"melody": {"behind": -0.05}}})["notes"][0]["start"] == 0.95


# A musician

def test_behind_and_ahead():
    notes, p = melody({"behind": 0.04})
    before = named(SOLVENTLESS["notes"])
    assert all(n["start"] == pytest.approx(before[n["id"]]["start"] + 0.04, abs=2e-6) and n["timing"]["behind"] == 0.04 for n in notes)
    assert changed(SOLVENTLESS, p) == {n["id"] for n in notes} and p["clock"] == SOLVENTLESS["clock"]
    assert p["musicians"]["melody"]["clock"][:2] == [0.04, 0.415] and "clock" not in p["musicians"]["bass"]
    assert set(map(tuple, compare(SOLVENTLESS, p)["notes"]["because"].values())) == {("timing",)}
    ahead, _ = melody({"behind": [[0, -0.03], [16, -0.03], [16, 0.05]]})
    assert ahead[0]["start"] == 0 and ahead[0]["timing"] == {"behind": -0.03, "wait": 0.03}
    assert {n["timing"]["behind"] for n in ahead if n["beat"] < 16} == {-0.03} and {n["timing"]["behind"] for n in ahead if n["beat"] >= 16} == {0.05}


def test_a_clock_of_its_own():
    notes, p = melody({"pace": [[0, 1], [32, 0.95], [32, 1]]})
    steps = 20000
    late = sum(1 / (1 - 0.05 * (i + 0.5) / steps) - 1 for i in range(steps)) * 32 * BEAT_S / steps
    assert named(notes)["melody:32"]["timing"]["pace"] == pytest.approx(late, abs=1e-4)
    assert {n["timing"]["pace"] for n in notes if n["beat"] >= 32} == {named(notes)["melody:32"]["timing"]["pace"]}  # as late as it gets, it stays
    assert p["musicians"]["melody"]["clock"][32] == pytest.approx(12 + late, abs=1e-4)


def test_places_in_the_beat_and_the_bar():
    notes, _ = melody({"swing": 0, "beat": [0, 0.02], "bar": [0, 0, 0.01, 0], "accents": [3, 0, 1, 0]})
    for n in notes:
        off, beat = n["beat"] % 1 >= 0.5, int(n["beat"] % 4)
        assert n["timing"] == {**({"beat": 0.02} if off else {}), **({"bar": 0.01} if beat == 2 else {})}
        assert n.get("dynamics", {}) == {0: {"accent": 3}, 2: {"accent": 1}}.get(beat, {})
    p = timed({"swing": 0, "musicians": {"melody": {"swing": 1}}})
    assert {n["part"] for n in p["notes"] if "swing" in n["timing"]} == {"melody"}


def test_what_is_thrown_for_is_as_large_as_asked_and_each_has_their_own():
    p = perform(MOODS["Techno"], seed=5, phrases=40, parts=["drums", "bass"], timing={"musicians": {"all": {"jitter": 0.01, "drift": {"seconds": 0.02, "beats": 4}, "touch": 2}}})
    at = {part: {n["beat"]: n for n in p["notes"] if n["part"] == part} for part in ("drums", "bass")}
    jitter = {part: [n["timing"].get("jitter", 0) for n in notes.values()] for part, notes in at.items()}
    assert len(jitter["drums"]) > 1000 and all(statistics.pstdev(x) == pytest.approx(0.01, rel=0.1) and abs(statistics.mean(x)) < 0.001 and max(map(abs, x)) <= 0.03 for x in jitter.values())
    assert statistics.pstdev(n["dynamics"].get("touch", 0) for n in at["drums"].values()) == pytest.approx(2, rel=0.1)
    drift = {part: [a for a, _ in p["timing"]["musicians"][part]["drift"]] for part in at}
    alike = lambda x, y: statistics.correlation(x, y)
    for x in drift.values():
        assert statistics.pstdev(x) == pytest.approx(0.02, rel=0.25) and alike(x[4:], x[:-4]) == pytest.approx(math.exp(-1), abs=0.2) and alike(x[1:], x[:-1]) > 0.7
    both = [b for b in at["drums"] if b in at["bass"]]
    assert abs(alike(drift["drums"], drift["bass"])) < 0.3 and abs(alike(*([at[part][b]["timing"].get("jitter", 0) for b in both] for part in at))) < 0.15
    for n in p["notes"]:  # all of one attack goes together
        assert n["timing"].get("jitter") == at[n["part"]][n["beat"]]["timing"].get("jitter")


def test_a_hesitation_and_how_it_is_caught_up_with():
    how = {"chance": 0.05, "seconds": 0.3, "recover": 2}
    notes, p = melody({"hesitate": how})
    made = [d for d in p["decisions"] if d["what"] == "hesitate"]
    assert len(made) == len({n["beat"] for n in notes}) and {d["outcome"] for d in made} == {False, 0.3} and {d["chance"] for d in made} == {0.05}
    q = edited(timed({"musicians": {"melody": {"hesitate": {**how, "chance": 0}}}}), {"decide": "melody:16:hesitate", "as": 0.4})
    late = {n["beat"]: n["timing"]["hesitate"] for n in q["notes"] if "hesitate" in n["timing"]}
    assert late[16] == 0.4 and late[17] == pytest.approx(0.2) and max(late) < 18 and named(q["decisions"])["melody:16:hesitate"]["notes"][0] == "melody:16"
    assert set(compare(SOLVENTLESS, q)["notes"]["because"]) == set(named(q["decisions"])["melody:16:hesitate"]["notes"])
    stays, _ = melody({"hesitate": {"chance": 1 / 40, "seconds": [0.1, 0.2], "recover": False}})
    late = [n["timing"].get("hesitate", 0) for n in sorted(stays, key=lambda n: n["beat"])]
    assert late == sorted(late) and late[-1] > 0.1
    in_time(timed({"musicians": {"all": {"hesitate": {"chance": 0.2, "seconds": 1, "recover": 0}}}}))  # and no one overtakes themselves


def test_a_missed_attack():
    notes, p = melody({"miss": 0.1})
    lost = {n["id"] for n in notes if n.get("missed")}
    assert lost and lost == {i for d in p["decisions"] if d["what"] == "miss" and d["outcome"] for i in d["notes"]} and not lost & {e["note"] for e in p["events"]}
    q = edited(p, {"decide": f"{min(lost)}:miss", "as": False})
    assert changed(p, q) == {min(lost)} and min(lost) in {e["note"] for e in q["events"]}
    out = edited(timed({"musicians": {"all": {"miss": {"chance": 0, "beats": 4}}}}), {"decide": "melody:16:miss", "as": True})
    assert {n["id"] for n in out["notes"] if n.get("missed")} == {n["id"] for n in out["notes"] if n["part"] == "melody" and 16 <= n["beat"] < 20}
    dobro = perform(MOODS["Cognitive Surrender"], seed=1, phrases=2, timing={"musicians": {"melody": {"miss": 0.2}}})
    in_time(dobro)  # the string goes on ringing
    assert not {n["id"] for n in dobro["notes"] if n.get("missed")} & {x["id"] for g in dobro["gestures"] for x in g["notes"]}


def test_how_loud():
    notes, p = melody({"level": [[0, -12], [64, 0]], "swell": 6})
    a, b = named(SOLVENTLESS["events"]), named(p["events"])
    for n in notes:
        assert b[n["id"]]["gain"] == pytest.approx(a[n["id"]]["gain"] * 10 ** (sum(n.get("dynamics", {}).values()) / 20), rel=1e-4) and n["gain"] == named(SOLVENTLESS["notes"])[n["id"]]["gain"]
    assert named(notes)["melody:0"]["dynamics"] == {"level": -12, "swell": -6} and "swell" not in named(notes)["melody:8"]["dynamics"]


# Edited

def test_an_edit_leaves_everyone_as_late_as_they_were():
    p = timed({"rubato": 0.05, "musicians": {"all": {"drift": 0.02, "jitter": 0.01, "touch": 1}}})
    before = named(p["notes"])
    for x in ({"omit": "bar:16"}, {"insert": "phrase:0", "at": 16}, {"change": "melody:24", "midi": 62}, {"change": "chord:32", "to": "Dm"}, {"insert": {"beats": 2}, "at": 20}, {"omit": "melody:24"}):
        q = edited(p, x)
        in_time(q)
        late = lambda n: ({k: v for k, v in n["timing"].items() if k != "wait"}, n.get("dynamics"))
        assert all(late(n) == late(before[n["id"]]) for n in q["notes"] if n["id"] in before), x
    again = edited(p, {"repeat": "bar:16"})
    copies = [n for n in again["notes"] if n.get("repeats")]
    assert len(copies) > 10 and all(n["timing"] == before[n["repeats"]]["timing"] for n in copies)  # with the same small errors
    own = edited(p, {"repeat": "bar:16"}, propagate=True)
    in_time(own)
    assert not any(n["timing"] == before[n["repeats"]]["timing"] for n in own["notes"] if n.get("repeats") in before)


def test_one_note_by_hand():
    p = timed({"musicians": {"melody": {"behind": 0.02, "jitter": 0.004}}})
    q = edited(p, {"change": "melody:24", "late": 0.05}, {"change": "melody:26", "missed": True})
    a, b = named(p["notes"]), named(q["notes"])
    assert changed(p, q) == {"melody:24", "melody:26"} and b["melody:24"]["timing"] == {**a["melody:24"]["timing"], "asked": 0.05}
    assert compare(p, q)["notes"]["because"] == {"melody:24": ["asked"], "melody:26": ["asked"]} and compare(p, q)["events"]["gone"] == ["melody:26"]
    assert changed(p, edited(q, {"change": "melody:24", "late": 0}, {"change": "melody:26", "missed": False})) == set()
    new = named(edited(p, {"insert": {"part": "melody", "midi": 60, "beat": 24.75, "beats": 0.25, "late": -0.01}})["notes"])["melody:24.75:new"]
    assert new["timing"]["behind"] == 0.02 and new["timing"]["asked"] == -0.01 and "jitter" in new["timing"]


def test_another_timing_changes_what_it_names():
    p = timed({"tempo": 150, "musicians": {"all": {"jitter": 0.01}, "bass": {"behind": 0.03}}})
    q = edited(p, {"timing": {"musicians": {"bass": {"behind": 0.06}}}})
    assert {n["id"] for n in q["notes"] if n["part"] == "bass"} == changed(p, q) and q["clock"] == p["clock"]
    r = edited(q, {"timing": {"tempo": None, "musicians": {"all": None}}})
    assert r["clock"] == SOLVENTLESS["clock"] and [x["id"] for x in compare(SOLVENTLESS, r)["notes"]["changed"]] == [n["id"] for n in r["notes"] if n["part"] == "bass"]
    other = edited(p, {"timing": {"seed": 9}})  # other dice for the timing alone
    assert {n["timing"].get("jitter") for n in other["notes"]}.isdisjoint({n["timing"].get("jitter") for n in p["notes"]} - {None}) and other["decisions"] == p["decisions"]


@pytest.mark.parametrize("name", ["Solventless Hop", "Cognitive Surrender", "Dawn"])
def test_a_branch_and_a_longer_performance_begin_the_same(name):
    spec = {"rubato": 0.05, "phrases": {"arch": 0.1}, "musicians": {"all": {"drift": 0.02, "jitter": 0.01, "hesitate": 0.05, "miss": 0.05}}}
    p, longer = (perform(MOODS[name], seed=3, phrases=k, timing=spec) for k in (2, 3))
    n = len(p["composition"]["beats"])
    assert longer["clock"][:n + 1] == p["clock"]
    late = named(longer["notes"])
    assert all(late[x["id"]]["timing"] == x["timing"] for x in p["notes"])
    q = edited(p, {"branch": n // 2, "seed": 9})
    in_time(q)
    a, b = ({x["id"]: x for x in y["notes"] if x["beat"] < n // 2} for y in (p, q))
    assert a == b and p["clock"][:n // 2 + 1] == q["clock"][:n // 2 + 1] and p["clock"][-1] != q["clock"][-1]


def ways(rng, n, parts):
    """Any timing."""
    def curve(low, high):
        if rng.random() < 0.4:
            return round(rng.uniform(low, high), 3)
        return [[at, round(rng.uniform(low, high), 3)] for at in sorted(rng.choices(range(n + 1), k=rng.randint(1, 4)))]

    clock = {"tempo": curve(60, 220), "pace": curve(0.7, 1.4), "phrases": {"arch": rng.uniform(-0.2, 0.3), "slowing": rng.uniform(-0.2, 0.4), "over": rng.randint(1, 6)}, "rubato": 0.05,
             "pauses": [{"before": rng.randint(0, n - 1), "seconds": 0.4, "held": rng.random() < 0.5}], "swing": rng.random(), "seed": rng.randint(1, 9)}
    own = {"behind": curve(-0.08, 0.1), "pace": curve(0.95, 1.05), "swing": rng.random(), "beat": [0, 0.01], "bar": [0, 0.01, -0.01], "drift": {"seconds": 0.02, "beats": 1}, "jitter": 0.006,
           "hesitate": {"chance": 0.1, "seconds": [0.1, 0.4], "recover": rng.choice([False, 0, 2])}, "miss": rng.choice([0.05, {"chance": 0.03, "beats": 2}]), "level": curve(-6, 3), "swell": 4, "accents": [2, 0, 1, 0], "touch": 1.5}
    who = {part: {k: own[k] for k in rng.sample(list(own), rng.randint(1, 5))} for part in rng.sample([*parts, "all"], rng.randint(1, min(3, len(parts))))}
    return {**{k: clock[k] for k in rng.sample(list(clock), rng.randint(0, 3))}, "musicians": who}


@a_few("which", range(4), 1)
def test_every_chain_with_a_timing_holds_together(which):
    done = collections.Counter()
    for i in range(which, 60, 4):
        rng = random.Random(f"timing {i}")
        name = rng.choice(TUNES if i % 2 else list(MOODS))
        p = perform(MOODS[name], seed=i, phrases=rng.randint(1, 2))
        parts = [x for x in p["musicians"] if x != "texture"]
        if not parts:
            continue
        p = first = edited(p, {"timing": ways(rng, len(p["clock"]) - 1, parts)})
        in_time(p)
        for _ in range(3):
            note = rng.choice(p["notes"])
            x = rng.choice([*[lambda: some(rng, p)] * 4, lambda: {"timing": ways(rng, len(p["clock"]) - 1, parts)}, lambda: {"change": note["id"], "late": 0.03}, lambda: {"change": note["id"], "missed": True}])()
            try:
                q = vary(json.loads(json.dumps(p)), interventions=x, propagate=rng.random() < 0.5)
            except Invalid:
                continue
            in_time(q)
            why = compare(p, q)["notes"]["because"]
            done += collections.Counter(chains=1, notes=len(why), unexplained=sum(not w for w in why.values()))
            p = q
        assert but(vary(first, interventions=p["provenance"]["interventions"][1:]), "provenance") == but(p, "provenance"), (name, p["provenance"]["interventions"])
    assert done["chains"] > 25 and done["unexplained"] <= 0.01 * done["notes"], done


# In words

@pytest.mark.parametrize("x, words", [
    (3, "timing is an object, such as"), ({"speed": 3}, "timing has no speed: there are tempo"), ({"tempo": 5}, "tempo is a number from 10 to 600, not 5"), ({"tempo": "fast"}, "tempo is a number"),
    ({"tempo": []}, "a list of points"), ({"tempo": [[0, 100], [4]]}, "a list of points"), ({"tempo": [[4, 100], [0, 90]]}, "in the order of their beats"), ({"tempo": [[0.5, 100]]}, "is a whole beat"),
    ({"tempo": [[90, 100]]}, "from 0 to 72, not 90"), ({"tempo": 100, "clock": [0, 1]}, "it cannot go with tempo"), ({"clock": [1, 0.5]}, "go up"), ({"clock": 3}, "a list of seconds"),
    ({"phrases": {}}, "arch, slowing or both"), ({"phrases": {"slowing": 2}}, "the slowing of phrases is a number from -1 to 0.9"), ({"phrases": {"slowing": 0.1, "over": 1.5}}, "whole number"), ({"rubato": {"beats": 2}}, "rubato needs amount"),
    ({"pauses": {"before": 4}}, "pauses is a list"), ({"pauses": [{"before": 72, "seconds": 1}]}, "before the performance's end"), ({"musicians": {"kazoo": {}}}, "for the musicians there are, melody, pad, bass"),
    ({"musicians": {"melody": {"late": 1}}}, "the melody's timing has no late: there are behind"), ({"musicians": {"bass": 0.1}}, "the bass's timing is an object"), ({"musicians": {"melody": {"behind": 3}}}, "behind is a number from -2 to 2"),
    ({"musicians": {"melody": {"beat": 0.1}}}, "a list of numbers"), ({"musicians": {"melody": {"drift": {"beats": 2}}}}, "drift needs seconds"), ({"musicians": {"melody": {"hesitate": {"seconds": 1}}}}, "hesitate needs chance"),
    ({"musicians": {"melody": {"miss": {"chance": 0.1, "for": 2}}}}, "miss has chance, beats, not for")])
def test_a_timing_that_makes_no_sense_is_refused(x, words):
    for ask in (lambda: timed(x), lambda: edited(SOLVENTLESS, {"timing": x})):
        with pytest.raises(Invalid) as e:
            ask()
        assert words in str(e.value)


def test_more_that_makes_no_sense():
    p = timed({"musicians": {"melody": {"hesitate": 0.1}}})
    for x, words in (({"timing": {"tempo": 90}, "seed": 3}, "seed is not for it"), ({"change": "melody:4", "late": 20}, "late is a number from -10 to 10"), ({"change": "melody:4", "missed": 1}, "missed is true or false"),
                     ({"decide": "melody:4:hesitate", "as": -1}, "cannot come out as -1"), ({"decide": "melody:4:miss", "as": True}, "no decision melody:4:miss")):
        with pytest.raises(Invalid) as e:
            edited(p, x)
        assert words in str(e.value)


def test_a_state_with_long_numbers_is_played_as_it_is_kept():
    state = {**HOP, "shape": {**HOP["shape"], "swing": 0.31415926535, "tempo": 81.23456789}}
    p = perform(state, seed=1, phrases=2)
    assert p["provenance"]["state"]["shape"]["swing"] == 0.314159 and p == perform(p["provenance"]["state"], seed=1, phrases=2)


def test_what_performances_md_says_of_time():
    late, slowing = (timed({"musicians": {"melody": x}}) for x in ({"behind": 0.04}, {"pace": [[0, 1], [32, 0.97]]}))
    start = {n["id"]: n["start"] for n in slowing["notes"]}
    alike = [n["beat"] for n in late["notes"] if n["part"] == "melody" and abs(n["start"] - start[n["id"]]) < 0.02]
    assert (alike[0], alike[-1]) == (11, 18) and start["melody:32"] - 12 == pytest.approx(0.1837, abs=5e-5)
    layers = trace(slowing)["performance"]
    assert layers["musicians"]["melody"]["clock"][32] == start["melody:32"] and layers["timing"] == slowing["timing"]
