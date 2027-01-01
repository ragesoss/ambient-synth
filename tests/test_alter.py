"""A melody with some of its properties disturbed and others kept, and how much of one there is in another (ambient/alter.py; tunes.md)."""

import json
import re
from pathlib import Path

import pytest
from test_material import ALL, BAND, GRACE
from test_perform import edited

from ambient import breaks, compose, material, tunes
from ambient.alter import COSTS, MELODY, PROPERTIES, alter, likeness
from ambient.perform import perform
from ambient.state import MOODS, Invalid
from turns import a_few

OWN = {name: compose.tune(MOODS[name]) for name in tunes.TUNES}
REEL, WALTZ = OWN["Cedar Point Reel"], OWN["Perplexity Waltz"]
SLIDES = material.inspect(ALL["Slides"])
SUNG = {**OWN, **{name: t for name, t in ALL.items() if "notes" in t or "sections" in t}}


def shares(one, other, **options):
    return {k: x["share"] for k, x in likeness(one, other, **options).items()}


def lead(t):
    """The melody's own notes, without those that go along with them."""
    return [n for n in material.inspect(t)["notes"] if n["how"] != "double"]


def altered(t, seed=1, again=True, **options):
    """A tune, altered, with what is so of every one that is. `again`: it is altered twice, and is the same."""
    o = alter(t, seed=seed, **options)
    assert not again or o == alter(material.inspect(t), seed=seed, **options) == material.inspect(json.loads(json.dumps(o)))
    assert [n["id"] for n in lead(o)] == [n["id"] for n in lead(t)]
    kept, found = o["altered"][-1]["keep"], shares(t, o)
    assert all(found[k] in (1, None) for k in kept)
    return o


@pytest.mark.parametrize("name", SUNG)
def test_with_nothing_asked_it_is_the_tune(name):
    o = altered(SUNG[name])
    assert {k: x for k, x in o.items() if k != "altered"} == material.inspect(SUNG[name]) and o["altered"] == [{"seed": "1", "keep": []}]
    assert set(shares(SUNG[name], o).values()) <= {1, None} and shares(SUNG[name], o)["pitches"] == 1


@a_few("name", SUNG, 3)
def test_each_property_by_itself_and_what_is_kept(name):
    """Each one disturbed, while each other one is kept: that is, or it says why not."""
    t, done = material.inspect(SUNG[name]), 0
    for what in PROPERTIES:
        for keep in (*([k] for k in PROPERTIES if k != what), []):
            try:
                o = altered(t, again=False, **{what: 1}, keep=keep)
            except Invalid as e:
                assert "cannot be otherwise" in str(e) or "it has no ornaments" in str(e), (what, keep)
                continue
            done += 1
            assert shares(t, o)[what] < (1 if keep else 0.6), (what, keep)
    assert done > 30


@a_few("name", ["Cedar Point Reel", "Cognitive Surrender", "Perplexity Waltz"], 1)
def test_the_dose_is_the_share_that_is_otherwise(name):
    """Or as near to it as can be, as those that play the same again change together. And a larger one has the places of a smaller one,
    and some more."""
    for what in ("contour", "intervals", "strong", "chords"):
        before = set()
        for dose in (0, 0.2, 0.5, 0.8):
            found = likeness(OWN[name], alter(OWN[name], seed=5, **{what: dose}))[what]
            assert abs(1 - found["share"] - dose) < max(0.03, 2.01 / found["of"]), (what, dose)
            assert before <= set(found["differ"]), (what, dose)
            before = set(found["differ"])


def test_what_is_asked_of_one_moves_no_other():
    one, other = (likeness(REEL, alter(REEL, seed=2, contour=0.5, **more))["contour"] for more in ({}, {"rhythm": 1}))
    assert len(set(one["differ"]) & set(other["differ"])) > 0.9 * len(one["differ"])
    assert likeness(REEL, alter(REEL, seed=2, contour=0.5))["contour"] != likeness(REEL, alter(REEL, seed=3, contour=0.5))["contour"]


def test_one_can_bring_more_of_another_about():
    """Upside down, few of the notes on the strong beats can stay: more of them change than was asked."""
    for t in (SLIDES, WALTZ, ALL["Crooked"]):
        found = shares(t, altered(t, contour=1, strong=0.1))
        assert found["contour"] < 0.02 and found["strong"] < 0.8


def test_the_rest_changes_as_little_as_it_can():
    """The arrivals alone: little more than those four notes and what leads there. The rhythm or the ornaments: no pitch."""
    assert len(likeness(SLIDES, alter(SLIDES, seed=1, arrivals=1))["pitches"]["differ"]) <= 2 * len(lead(SLIDES)) / 25
    for what in ("rhythm", "ornaments"):
        found = shares(SLIDES, alter(SLIDES, seed=1, **{what: 1}))
        assert found["pitches"] == 1 and all(found[k] == 1 for k in COSTS if k not in (what, "strong"))


def test_the_tune_upside_down():
    o = altered(REEL, contour=1, keep=["intervals"])
    place = lambda m: 7 * ((m - 2) // 12) + [0, 2, 4, 5, 7, 9, 11].index((m - 2) % 12)  # in D
    sums = [place(a["midi"]) + place(b["midi"]) for a, b in zip(lead(REEL), lead(o))]
    assert len(set(sums)) == 1


def test_another_rhythm():
    o = altered(REEL, rhythm=1, keep=["strong", "arrivals"])
    bars = lambda t: [int(n["beat"] // 4) for n in lead(t)]
    assert bars(o) == bars(REEL)  # as many notes in each bar
    assert all(n["beat"] % 0.25 == 0 for n in lead(o)) and len({n["beat"] for n in lead(o)}) == len(lead(o))
    then = [n["beat"] for n in lead(o)][1:]
    assert all(abs(n["beat"] + n["beats"] - t) < 1e-6 for n, t in zip(lead(o), then))  # and each until the next, as they were
    some = altered(REEL, rhythm=0.5)
    moved = {b for b, one, other in zip(bars(REEL), lead(REEL), lead(some)) if one["beat"] != other["beat"]}
    assert abs(len(moved) - 16) <= 1  # of 32 bars, some of which are played again
    for name in ("Crooked", "odd", "Amazing Grace"):  # whatever the bars are, and with a pickup
        t = material.inspect(ALL[name])
        o = altered(t, rhythm=1)
        assert o["bars"] == t["bars"] and [p["beat"] for p in o["phrases"]] == [p["beat"] for p in t["phrases"]] and likeness(t, o)["rhythm"]["share"] < 0.3


def test_what_is_played_again_is_altered_again():
    for t in (REEL, SLIDES, WALTZ):
        form = material.inspect(t)
        for options in ({"contour": 0.5}, {"rhythm": 0.6, "intervals": 0.7}, {"strong": 0.5, "keep": ["contour"]}, {"chords": 1, "keep": ["melody"]}):
            o, same, kept = {n["id"]: n for n in lead(altered(t, **options))}, 0, 0
            of = lambda p: {round(n["beat"] - p["beat"], 6): n for n in form["notes"] if n["how"] != "double" and p["beat"] <= n["beat"] < p["beat"] + p["beats"]}
            for p in form["phrases"]:
                first = None if p["repeats"] is None else form["phrases"][p["repeats"]]
                for at, n in of(p).items() if first else ():
                    if (then := of(first).get(at)) and then["midi"] == n["midi"]:
                        a, b = o[n["id"]], o[then["id"]]
                        same, kept = same + 1, kept + (a["midi"] == b["midi"] and abs(a["beat"] - p["beat"] - b["beat"] + first["beat"]) < 1e-5)
            assert kept >= 0.93 * same > 20, options


def test_the_ornaments_go_to_other_notes():
    adorned = lambda t: {n["id"]: n["how"] for n in lead(t) if n["how"] != "pick"}
    o = altered(SLIDES, ornaments=1)
    assert not adorned(o).keys() & adorned(SLIDES).keys() and sorted(adorned(o).values()) == sorted(adorned(SLIDES).values())
    assert sum(n["how"] == "double" for n in o["notes"]) == sum(n["how"] == "double" for n in SLIDES["notes"])
    notes = lead(o)
    for before, n in zip(notes, notes[1:]):
        if n["how"] in breaks.LEGATO:
            low, high = breaks.LEGATO[n["how"]]
            assert low <= n["midi"] - before["midi"] <= high and n["midi"] != before["midi"]
    assert len(adorned(altered(SLIDES, ornaments=0.5)).keys() & adorned(SLIDES).keys()) == pytest.approx(len(adorned(SLIDES)) / 2, abs=4)
    plain = altered(SLIDES, contour=1)  # what cannot be played so any more is picked
    assert len(adorned(plain)) < len(adorned(SLIDES)) and adorned(plain).items() <= adorned(SLIDES).items()


def test_other_chords_under_the_same_melody():
    t = material.inspect(GRACE)
    o = altered(GRACE, chords=1, keep=["melody"])
    assert o["notes"] == t["notes"] and [(c["beat"], c["beats"]) for c in o["chords"]] == [(c["beat"], c["beats"]) for c in t["chords"]]
    assert not [c for c, was in zip(o["chords"], t["chords"]) if c["name"] == was["name"]] and shares(GRACE, o)["chords"] < 0.1
    again = [c["name"] == was["name"] for c, was in zip(t["chords"][1:4], t["chords"])]  # one that goes on goes on
    assert [c["name"] == was["name"] for c, was in zip(o["chords"][1:4], o["chords"])] == again == [True, False, False]
    some = altered(REEL, chords=0.5, keep=["melody"])
    changed = [c["name"] != was["name"] for c, was in zip(some["chords"], material.inspect(REEL)["chords"])]
    assert 0.3 < sum(changed) / len(changed) < 0.7


def test_it_says_what_it_is():
    o = altered(OWN["Mode Collapse"], contour=0.5, keep="rhythm")
    assert o["credit"] == {**OWN["Mode Collapse"]["credit"], "text": "Composed by Sage Ross; altered: contour"} and o["altered"] == [{"seed": "1", "contour": 0.5, "keep": ["rhythm"]}]
    again = altered(o, seed=2, strong=0.3)
    assert again["credit"]["text"] == "Composed by Sage Ross; altered: contour, strong beats" and [x["seed"] for x in again["altered"]] == ["1", "2"]
    p = perform(BAND, seed=1, tune=again, phrases=1)
    assert p["composition"]["credit"] == again["credit"] and p["provenance"]["options"]["tune"]["altered"] == again["altered"]
    assert alter({"key": "C", "notes": [[0, 1, 60], [1, 1, 62], [2, 2, 64]]}, seed=1, contour=1)["credit"] is None


# How much of it there is in what is played

@a_few("name", SUNG, 4)
def test_as_written_all_of_it_is_there(name):
    """In whichever key, on whichever instrument, every time through, and however much of it is played."""
    t = SUNG[name]
    phrases = len(material.inspect(t)["phrases"])
    for options in ({"phrases": 2 * phrases}, {"key": "Ab", "musicians": {"melody": "Mandolin"}}, {"phrases": 1}):
        p = perform(BAND, seed=1, tune=t, fidelity=1, moves={}, parts=["melody"], **options)
        if name != "melody":  # (it does not fit on every instrument)
            assert all(set(shares(t, p, time=k).values()) <= {1, None} for k in range(1, p["composition"]["times"] + 1)), options
        assert likeness(t, p)["pitches"]["of"] == (len(lead(t)) if options.get("phrases") != 1 or phrases == 1 else
                                                   sum(n["beat"] < material.inspect(t)["phrases"][1]["beat"] for n in lead(t)))


@a_few("name", SUNG, 4)
def test_an_altered_tune_is_as_like_when_it_is_played(name):
    """As it is written, in another key and on another instrument: though not one of its notes says any more how much higher that is."""
    for options in ({"contour": 0.5, "intervals": 1, "strong": 1, "arrivals": 1, "keep": ["rhythm"]}, {"rhythm": 1, "intervals": 1, "strong": 1, "arrivals": 1, "keep": ["contour"]}):
        o = alter(SUNG[name], seed=1, **options)
        # Keep the whole line in range. Folding a low note up an octave would change its contour.
        p = perform(BAND, seed=1, tune=o, key="A", musicians={"melody": "Mandolin"}, fidelity=1, moves={}, parts=["melody"])
        assert likeness(SUNG[name], p) == likeness(SUNG[name], o)


def test_less_of_it_is_left_the_further_they_go():
    found = [shares(REEL, perform(MOODS["Cedar Point Reel"], seed=1, fidelity=f, parts=["melody"])) for f in (1, 0.75, 0.5, 0.25, 0)]
    for what in ("rhythm", "contour", "intervals", "strong", "pitches"):
        assert [x[what] for x in found] == sorted((x[what] for x in found), reverse=True) and found[0][what] == 1 and found[-1][what] < 0.2
    assert [x["arrivals"] for x in found] == [1, 1, 1, 1, 0]


def test_what_was_done_by_hand_is_seen():
    one = perform(MOODS["Solventless Hop"], seed=1, fidelity=1, moves={}, parts=["melody"])
    t = OWN["Solventless Hop"]
    other = edited(one, {"change": "melody:4", "midi": 60}, {"insert": {"beats": 2}, "at": 8}, {"omit": "melody:20"}, {"insert": {"part": "melody", "midi": 60, "beat": 9, "beats": 0.5}})
    found = likeness(t, other)
    assert found["pitches"]["differ"] == ["4", "20"] and found["rhythm"]["differ"] == ["20"] and found["strong"]["differ"] == ["4", "20"]
    assert found["contour"]["differ"] == ["4", "4.5", "20", "20.5"]
    copy = edited(one, {"repeat": "phrase:0"})
    assert set(shares(t, copy, time=2).values()) == {1, None} and likeness(t, copy, time=2)["pitches"]["of"] == 32


def test_two_tunes():
    higher = {**GRACE, "notes": [[b, n, m + 12] for b, n, m in GRACE["notes"]]}
    in_a = {**GRACE, "key": "A", "notes": [[b, n, m + 2] for b, n, m in GRACE["notes"]], "chords": GRACE["chords"].replace("D", "E").replace("G", "A").replace("C", "D")}
    for other in (GRACE, higher, in_a):
        assert set(shares(GRACE, other).values()) == {1, None}
    one = {**GRACE, "notes": [[b, n, 71 if b == 6 else m] for b, n, m in GRACE["notes"]]}
    found = likeness(GRACE, one)
    assert [found[k]["differ"] for k in ("pitches", "strong", "contour", "intervals", "rhythm")] == [["6"], ["6"], ["6"], ["8"], []]  # up as far as it went down
    assert found["contour"]["of"] == 31 and likeness(GRACE, {**GRACE, "notes": GRACE["notes"][:16]})["pitches"]["share"] == 0.5


def test_what_makes_no_sense():
    t, p = GRACE, perform(BAND, seed=1, tune=GRACE, phrases=1)
    for call, words in [
        (lambda: alter(t, seed=1, contour=2), "contour is a number from 0 to 1, not 2"), (lambda: alter(t, seed=1, contour=0.5, keep="contour"), "its contour cannot be kept and disturbed at once"),
        (lambda: alter(t, seed=1, strong=1, keep=["melody"]), "its strong beats cannot be kept and disturbed"), (lambda: alter(t, seed=1, keep=["tone"]), "there are rhythm, contour"),
        (lambda: alter(t, seed=1, ornaments=1), "it has no ornaments"), (lambda: alter(t, seed=1, arrivals=0.05), "a dose of 0.05 is too little to change its arrivals: there are 4 places"),
        (lambda: alter({"key": "C", "notes": [[0, 2, 60], [2, 2, 64]]}, seed=1, contour=1, keep=["strong", "arrivals"]), "its contour cannot be otherwise while its strong beats and arrivals stay as they are"),
        (lambda: alter({"key": "C", "chords": "C"}, seed=1, contour=1), "it has chords and no melody"), (lambda: alter({"key": "C", "notes": [[1, 1, 60]]}, seed=1, strong=1), "no note of it begins on a strong beat"),
        (lambda: alter({"key": "C", "notes": [[0, 1, 60]]}, seed=1, contour=1), "it has one note, and no steps"),
        (lambda: alter(ALL["odd"], seed=1, arrivals=0.6, strong=0, keep=["rhythm", "contour", "intervals"]), "its arrivals cannot be otherwise while its rhythm and contour and intervals stay as they are, not with these doses of its strong beats"),
        (lambda: likeness(p, t), "the first is a tune"), (lambda: likeness(t, p, time=3), "there is no time 3 through the tune: there is 1"), (lambda: likeness(t, p, time=0), "time"),
        (lambda: likeness(t, perform(MOODS["Bluegrass"], seed=1, phrases=1)), "a performance without a tune"), (lambda: likeness({"key": "C", "notes": [[0.3, 1, 60]]}, t), "no note in common"),
    ]:
        with pytest.raises(Invalid, match=re.escape(words)):
            call()


def test_what_tunes_md_says_of_it():
    said = (Path(__file__).parent.parent / "tunes.md").read_text(encoding="utf-8")
    section = said.partition("## Some of it kept, some disturbed")[2].partition("\n## ")[0]
    assert re.findall(r"^\| `(\w+)` \|", section, re.M) == list(PROPERTIES)
    its, played = OWN["Mode Collapse"], lambda **how: perform(MOODS["Mode Collapse"], seed=1, **how)
    found = likeness(its, alter(its, seed=1, contour=0.5, keep=["rhythm", "strong", "arrivals"]))
    share, differ, same = re.search(r"share: ([\d.]+), of: 85, differ: \[(.*), \.\.\.\] \}: (\d+) of its 85 steps", section).groups()
    assert (found["contour"]["share"], found["contour"]["of"], 85 - len(found["contour"]["differ"])) == (float(share), 85, int(same)) and found["strong"]["share"] == 1
    assert found["contour"]["differ"][:3] == json.loads(f"[{differ}]")
    conditions = re.findall(r'^  "([^"]+)": \{ (.*) \},$', section, re.M)
    assert len(conditions) == len(re.findall(r'^  "', section, re.M)) == 5
    for name, given in conditions:  # each leaves what it says, and is played so
        options = json.loads("{" + re.sub(r"(\w+):", r'"\1":', given) + "}")
        o = alter(its, seed=1, **options)
        found = likeness(its, o)
        assert all(found[k]["share"] == 1 for k in options["keep"] if k != "melody") and all(found[k]["share"] < 0.55 for k in options if k != "keep"), name
        assert likeness(its, played(tune=o, fidelity=1, moves={})) == found, name
    half = shares(its, played(fidelity=0.5))
    assert re.findall(r"contour\.share;  // (.*)", section) == [str(half["contour"])]


def test_what_tunes_md_says_is_left():
    """Each tune played four times, and not twenty as for the table there: about as much."""
    said = (Path(__file__).parent.parent / "tunes.md").read_text(encoding="utf-8").partition("## Some of it kept, some disturbed")[2].partition("\n## ")[0]
    rows = {float(f): [float(x) for x in row.split("|")] for f, row in re.findall(r"^\| (0\.\d+) \| (.*) \|$", said, re.M)}
    assert list(rows) == [0.9, 0.75, 0.5, 0.25]
    for fidelity in (0.75, 0.25):
        got = [likeness(OWN[name], perform(MOODS[name], seed=seed, fidelity=fidelity, parts=["melody"])) for name in OWN for seed in range(4)]
        for what, share in zip(PROPERTIES, rows[fidelity], strict=True):
            of = sum(x[what]["of"] for x in got)
            assert abs(1 - sum(len(x[what]["differ"]) for x in got) / of - share) < 0.06, (what, fidelity)
