"""How likely each move of the players is, one by one (ambient/moves.py; performances.md, "What they do with a tune")."""

import collections
import random
import re
from pathlib import Path

import pytest
from test_material import BAND, CROOKED, GRACE, SLIDES
from test_perform import SOLVENTLESS, TUNES, but, changed, edited, named, some, whole

from ambient import moves
from ambient.perform import compare, perform, vary
from ambient.state import MOODS, Invalid
from turns import a_few

ON_A_TUNE = {"Slides": moves.MOVES["melody"][:9], "Mode Collapse": [x for x in moves.MOVES["melody"][:9] if x != "lick"],
             "Solventless Hop": [x for x in moves.MOVES["melody"][:9] if x not in ("lick", "octave")]}  # the last two of all are for a line of their own


def made(p, what=None):
    return {d["id"]: d["outcome"] for d in p["decisions"] if d["outcome"] not in (False, None) and d["what"] not in ("density", "thin") and what in (None, d["what"])}


def lead(name, m, seed=1, **more):
    """The melody of a preset by itself, or of the tests' own tune, some of whose notes are slid to."""
    state, its = (BAND, {"tune": SLIDES}) if name == "Slides" else (MOODS[name], {})
    return perform(state, seed=seed, parts=["melody"], moves=m, **{"fidelity": 1, **its, **more})


@a_few("name, move", [(name, move) for name, own in ON_A_TUNE.items() for move in own], 12)
def test_a_move_by_itself(name, move):
    written = lead(name, None)
    assert made(written) == {} and [n["id"] for n in written["notes"]] == [n["id"] for n in written["composition"]["melody"]]
    some_, more, all_ = (lead(name, {move: x}) for x in (0.3, 0.6, 1))
    for p in (some_, more, all_):
        whole(p)
        assert {d["what"] for d in p["decisions"] if d["id"] in made(p)} <= {move, "slide", "slide-in"}  # (these two of a bar that leaves the tune)
        assert {d["chance"] for d in p["decisions"] if d["what"] == move} == {p["provenance"]["options"]["moves"][move]}
        because = compare(written, p)["notes"]["because"]
        assert {i for i, why in because.items() if not any(x.endswith(f":{move}") or x in because for x in why)} == set()
    a, b = made(some_, move).keys(), made(more, move).keys()
    assert made(all_, move) and (a <= b or move in ("octave", "ornament"))  # (whether there is room hangs on the phrase before; a triplet takes the next note)
    assert changed(lead(name, {move: 0}), written) == set()


def test_a_major_lick_cannot_displace_an_approach_to_a_minor_chord():
    off, on = (lead("Lando's Wager", {"lick": x, "approach": 1}, phrases=2) for x in (0, 1))
    assert "melody:28:approach" in made(on, "approach")
    assert "melody:28:lick" not in named(on["decisions"])
    assert not changed(off, on)


def test_what_is_not_named_is_as_it_was():
    usual = lead("Slides", None, fidelity=0.5)
    no_fills = lead("Slides", {"fill": 0}, fidelity=0.5)
    assert made(usual, "fill") and not made(no_fills, "fill")
    a, b = named(usual["decisions"]), named(no_fills["decisions"])
    assert {i for i in a.keys() & b.keys() if a[i]["what"] in ("substitute", "anticipate") and a[i]["outcome"] != b[i]["outcome"]} == set()
    assert all(a[i].get("chance") == b[i].get("chance") for i in a.keys() & b.keys() if a[i]["what"] in ("substitute", "anticipate", "free", "octave"))


def test_kinds_of_a_move():
    kinds = collections.Counter()
    for seed in range(12):
        p = lead("Solventless Hop", {"ornament": {"hammer": 0.25, "slide-in": 0.15}}, seed)
        for d in (d for d in p["decisions"] if d["what"] == "ornament"):
            of = dict(zip(d["from"], d["odds"]))
            assert d["chance"] == pytest.approx(0.15 + 0.25 * ("hammer" in of)) and of["slide-in"] * d["chance"] == pytest.approx(0.15, abs=1e-4)
            assert {k for k, x in of.items() if x} <= {"hammer", "slide-in"}
            kinds[d["outcome"]] += 1
            kinds["hammer can"] += "hammer" in of
    assert set(kinds) == {False, "hammer", "slide-in", "hammer can"}
    n = sum(kinds.values()) - kinds["hammer can"]
    assert kinds["slide-in"] / n == pytest.approx(0.15, abs=0.03) and kinds["hammer"] / kinds["hammer can"] == pytest.approx(0.25, abs=0.03)
    # and those that are not named keep the chance that they have, as far as there is room
    usual, other = (named(lead("Solventless Hop", m, fidelity=0.5)["decisions"]) for m in (None, {"ornament": {"hammer": 0}}))
    x = next(i for i, d in usual.items() if d["what"] == "ornament" and "hammer" in d.get("from", ()) and i in other and other[i]["from"] == d["from"])
    a, b = (dict(zip(d["from"], [d["chance"] * o for o in d["odds"]])) for d in (usual[x], other[x]))
    assert b["hammer"] == 0 < a["hammer"] and all(b[k] == pytest.approx(a[k], abs=1e-4) for k in a if k != "hammer")
    few, many = (made(lead("Solventless Hop", {"ornament": {"slide-in": x}}), "ornament").keys() for x in (0.2, 0.7))
    assert few < many
    full = lead("Solventless Hop", {"ornament": {"slide-in": 1}}, fidelity=0.5)
    assert {d["outcome"] for d in full["decisions"] if d["what"] == "ornament"} == {"slide-in"}
    assert set(made(lead("Slides", {"approach": {"chromatic": 1}}), "approach").values()) == {"chromatic"}
    assert set(made(lead("Slides", {"fill": {"roll": 1}}), "fill").values()) == {"roll"}
    assert made(lead("Slides", {"fill": {"roll": 1}}, musicians={"melody": "Fiddle"})) == {}  # it has no roll


@a_few("name", TUNES, 3)
def test_as_an_intervention_it_is_the_same(name):
    m = {"fill": 0.6, "ornament": {"slide-in": 0.3}, "approach": 1, "walk-up": 0}
    p, there = perform(MOODS[name], seed=5), perform(MOODS[name], seed=5, moves=m)
    q = edited(p, {"moves": m})
    played = lambda x: [{k: v for k, v in n.items() if k not in ("string", "fret")} for n in x["notes"]]  # (a note that was there stays on its string)
    assert played(q) == played(there) and q["decisions"] == there["decisions"] and changed(p, q)
    assert edited(p, {"moves": {"fill": 0.6, "approach": 0.2}}, {"moves": {"ornament": {"slide-in": 0.3, "pull": 0.5}, "approach": 1}}, {"moves": {"ornament": {"pull": None}, "walk-up": 0}})["decisions"] == q["decisions"]
    for back in (None, {k: None for k in m}):
        assert but(edited(q, {"moves": back}), "provenance") == but(p, "provenance") and played(edited(there, {"moves": back})) == played(p)
    assert all(e["propagate"] for e in q["provenance"]["interventions"])


def test_the_band_has_moves_too():
    state = {**MOODS["Red Wing"], "beat": {**MOODS["Red Wing"]["beat"], "bass": "Walk-ups", "pulse": "Arp"}}
    state["layers"] = {**state["layers"], "pulse": {"voice": "Kalimba", "level": 0.5}, "bass": {"voice": "Upright", "level": 0.8}}
    for move, part in [("walk-up", "bass"), ("play", "pulse")]:
        none, every = (perform(state, seed=1, moves={move: x}) for x in (0, 1))
        assert not made(none, move) and all(d["outcome"] for d in every["decisions"] if d["what"] == move) and made(every, move)
        assert {(named(none["notes"]).get(i) or named(every["notes"])[i])["part"] for i in changed(none, every)} == {part}


def test_a_note_that_rings_on_under_the_next_still_does():
    written = lead("Slides", None)  # its melody:26 is four beats long, with notes at 27, 28 and 29
    assert named(written["notes"])["melody:26"]["beats"] == 4
    d = next(d["id"] for d in written["decisions"] if d["what"] == "ornament" and d["beat"] in (17, 18, 19, 20))
    for p in (edited(written, {"decide": d, "as": "slide-in"}), edited(written, {"decide": d, "as": "slide-in"}, propagate=True)):
        assert changed(written, p) == {d.removesuffix(":ornament")}
    tune = {"key": "G", "tempo": 120, "chords": "G | C | D | G", "notes": [[0, 3, 67], [3, 4, 55], [4, 1, 72], [5, 1, 71], [6, 2, 69], [8, 4, 66], [12, 4, 67]]}
    written = perform(MOODS["Song"], seed=1, tune=tune, fidelity=1, parts=["melody"], musicians={"melody": "Fiddle"})
    free = edited(written, {"decide": "melody:4:free", "as": True})  # but not into a bar that leaves the tune
    assert [named(p["notes"])["melody:3"]["beats"] for p in (written, free)] == [4, 1] and "melody:4:free:0" in named(free["notes"])


def test_a_decision_can_still_be_told():
    p = lead("Slides", {"ornament": {"slide-in": 0.2}, "fill": 0})
    d = next(d for d in p["decisions"] if d["what"] == "ornament" and not d["outcome"] and "double" in d["from"])
    for propagate in (False, True):
        q = edited(p, {"decide": d["id"], "as": "double"}, propagate=propagate)
        assert named(q["decisions"])[d["id"]]["outcome"] == "double" and changed(p, q) == {d["id"][:-9], d["id"][:-9] + ":double"}
        assert named(edited(p, {"decide": d["id"], "as": True}, propagate=propagate)["decisions"])[d["id"]]["outcome"] == "slide-in"
        x = named(edited(q, {"decide": d["id"], "as": False}, propagate=propagate)["decisions"])[d["id"]]
        assert x["outcome"] is False and x["chance"] == 0.2
    fill = next(d["id"] for d in p["decisions"] if d["what"] == "fill")
    assert made(edited(p, {"decide": fill, "as": "run"}), "fill") == {fill: "run"}


def test_what_was_done_by_hand_stays():
    p = edited(SOLVENTLESS, {"change": "melody:4", "gain": 0.123}, {"omit": "melody:60"}, {"decide": "melody:6.5:ornament", "as": False})
    q = edited(p, {"moves": {"approach": 1}})
    b = named(q["notes"])
    assert b["melody:4"]["gain"] == 0.123 and "melody:60" not in b and b["melody:6.5"]["how"] == "pick" and len(made(q, "approach")) > len(made(p, "approach"))
    assert changed(p, q) == changed(SOLVENTLESS, edited(SOLVENTLESS, {"moves": {"approach": 1}}))


@a_few("which", range(3), 1)
def test_whatever_is_done_after_it(which):
    done = 0
    for i, name in enumerate([*TUNES, "Country", GRACE, CROOKED]):
        rng = random.Random(f"{which} {i}")
        chances = lambda: {k: rng.choice([0, 0.5, 1, None, {rng.choice(moves.KINDS[k]): 0.5}] if k in moves.KINDS else [0, 0.5, 1, None]) for k in rng.sample(moves.ALL, 4)}
        tune = {"tune": name} if isinstance(name, dict) else {}
        p = perform(BAND if tune else MOODS[name], seed=i, phrases=3, moves=chances(), **({} if name == "Country" else {"fidelity": rng.choice([0.4, 1])}), **tune)
        for x in (some(rng, p), {"moves": chances()}, some(rng, p)):
            try:
                q = vary(p, interventions=x, propagate=rng.random() < 0.5)
            except Invalid:
                continue
            whole(q)
            assert compare(q, q)["same"] and all(compare(p, q)["notes"]["because"].values())
            p, done = q, done + 1
    assert done > 12


def test_a_copied_walk_up_declined_on_replay():
    p = perform(BAND, tune=CROOKED, seed=22, phrases=3, fidelity=1)
    copy = vary(p, interventions={"repeat": "phrase:0", "times": 2}, propagate=False)
    replay = vary(copy, interventions={"moves": {"walk-up": 0.5}}, propagate=False)
    for a, b in ((copy, replay), (replay, copy)):
        assert compare(a, b)["notes"]["because"]["bass:4@5"] == ["bass:0@5:walk-up"]


def test_a_note_early_in_a_bar_that_leaves_the_tune():
    """It would not be played there: so it is not early."""
    tune = {"key": "G", "tempo": 120, "chords": "G | C | D | G", "notes": [[b, 1, 67 + b % 5] for b in range(16)]}
    p = perform(MOODS["Song"], seed=1, tune=tune, fidelity=1, parts=["melody"], moves={"free": 1, "anticipate": 1})
    there = named(p["notes"])
    assert "melody:4:free:0" in there and "melody:8" not in there and "melody:12" in there and "melody:12:anticipate" not in named(p["decisions"])


def test_every_note_that_is_different_says_why():
    """Also the last of a bar that leaves the tune, which leads to the tune's next, however far away that is."""
    for i in range(40):
        rng = random.Random(i)
        chances = lambda: {k: rng.choice([0, 0.5, 1]) for k in rng.sample(moves.MOVES["melody"][:9], 4)}
        p = perform(MOODS["Perplexity Waltz"], seed=i, phrases=3, parts=["melody"], moves={**chances(), "free": 0.6})
        assert all(compare(p, edited(p, {"moves": chances()}))["notes"]["because"].values())


def test_what_performances_md_says():
    said = (Path(__file__).parent.parent / "performances.md").read_text(encoding="utf-8")
    section = said.partition("## What they do with a tune")[2].partition("\n## ")[0]
    words = lambda x: re.findall(r"`([\w-]+)`", x)
    rows = [(words(name), words(what)) for name, what in re.findall(r"^\| (`.*?) \| (.*?) \|", section, re.M)[1:]]
    assert sorted(x for names, _ in rows for x in names) == sorted(moves.ALL)
    assert all(set(moves.KINDS[names[0]]) <= set(what) for names, what in rows if names[0] in moves.KINDS)
    play = lambda m: perform(MOODS["Mode Collapse"], seed=1, fidelity=1, moves=m)
    line, into = lambda p: [n for n in p["notes"] if n["part"] == "melody"], lambda p: {i for i in made(p) if i.startswith("melody")}
    written, filled, slid, slid6 = play({}), play({"fill": 1}), play({"ornament": {"slide-in": 0.3}}), play({"ornament": {"slide-in": 0.6}})
    assert (len(line(written)), len(line(filled)), len(into(slid)), len(into(slid6))) == (86, 192, 17, 46) and into(slid) < into(slid6)
    assert compare(written, play({"approach": {"chromatic": 1}}))["first"] == {"start": 4, "events": ["melody:10", "melody:11.5:approach:0"]}
    assert len([n for n in edited(written, {"decide": "melody:0:density", "as": 5})["notes"] if n["part"] == "melody" and n["beat"] < 12]) == 5


def test_what_makes_no_sense():
    for given, words in [(3, "moves is an object"), ({"fil": 1}, "moves has no fil: there are substitute, anticipate"), ({"fill": 2}, "the chance of fill is a number from 0 to 1"),
                         ({"fill": True}, "a number from 0 to 1"), ({"fill": {"rum": 1}}, "fill has no kind rum: there are arpeggio, run"), ({"lick": {"run": 1}}, "lick has no kinds"),
                         ({"ornament": {"pull": 0.6, "hammer": 0.6}}, "the kinds of ornament have a chance of 1 at most"), ({"ornament": {"pull": -1}}, "the chance of ornament's pull is a number")]:
        with pytest.raises(Invalid, match=words):
            lead("Slides", given)
        with pytest.raises(Invalid, match=words):
            edited(SOLVENTLESS, {"moves": given})
    with pytest.raises(Invalid, match="moves is an intervention by itself"):
        edited(SOLVENTLESS, {"moves": {"fill": 1}, "seed": 3})
    with pytest.raises(Invalid, match="a chance of 1 at most"):  # also with what was asked for before
        edited(lead("Slides", {"ornament": {"pull": 0.6}}), {"moves": {"ornament": {"hammer": 0.6}}})
