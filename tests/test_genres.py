"""Tunes in other genres (ambient/genres.py, ambient/gypsy.py; genres.md): what has to be so in any of them, and in this one."""

import random
import re
import sys
import types
from pathlib import Path

import pytest

from ambient import breaks, genres, gypsy, harmony, music, samples, tunes
from ambient.conductor import Conductor, bar_seconds
from ambient.engine import Engine
from ambient.genres import EPS
from ambient.sounds import OF_BANDS, PATTERNS
from ambient.state import MOODS

from playing import Clock, run

ROOT = Path(__file__).resolve().parent.parent
every_one = pytest.mark.parametrize("name", tunes.ARRANGED)
REACH = {"Acoustic guitar": (40, 85), "Fiddle": (55, 93)}  # MIDI numbers: a guitar's 21st fret, and a fiddler's fourth position


def band_of(name, seed=1):
    c = Conductor(Engine(), random.Random(seed))
    c.apply(MOODS[name])
    return c.band


# any genre

@every_one
def test_it_has_a_preset_that_plays_it_and_the_tune_s_own_credit(name):
    t = tunes.ARRANGED[name]
    own = tunes.TUNES[name.rsplit(",", 1)[0]]
    assert tunes.playing(MOODS[name]) is t and genres.of(t) is genres.GENRES[t.genre] and genres.of(own) is None
    assert t.credit.startswith(own.credit) and (t.terms, t.terms_url, t.source) == (own.terms, own.terms_url, own.source)


@every_one
def test_its_chart_is_as_long_as_the_tune_and_says_what_can_be_played(name):
    t = tunes.ARRANGED[name]
    own = tunes.TUNES[name.rsplit(",", 1)[0]]
    assert sum(e["beats"] for e in t.loop) * t.k == t.melody.beats and t.melody.bars == own.melody.bars
    assert all(harmony.valid_chord(e["chord"]) for e in t.loop)


@every_one
def test_the_whole_tune_is_there_the_first_time(name):
    """Every note until the band stops, in order, on its beat or half a beat early."""
    band = band_of(name)
    lead = [(n.t, n.midi) for n in band.lines(0)[0]]
    at = 0
    for n in band.tune.melody:
        if band.silent(0, n.t):
            break
        found = next((i for i in range(at, len(lead)) if lead[i][1] == n.midi and -0.5 - EPS <= lead[i][0] - n.t <= EPS), None)
        assert found is not None, (n, lead[at:at + 3])
        at = found + 1
    assert at > 20


@every_one
@pytest.mark.parametrize("seed", range(4))
def test_everyone_stays_on_the_instrument_and_in_the_tune(name, seed):
    band, voices = band_of(name, seed), MOODS[name]["layers"]
    for pass_i in range(6):
        for line, part in zip(band.lines(pass_i), ("melody", "pulse")):
            idiom = breaks.IDIOMS.get(voices[part]["voice"], breaks.ANY)
            lo, hi = REACH.get(voices[part]["voice"], (idiom.lo, idiom.hi))
            assert all(lo <= n.midi <= hi for n in line), (pass_i, part)
            assert all(n.dur > 0 and 0 < n.vel <= 1.3 and 0 <= n.quick <= 1 and n.t < band.tune.beats for n in line)
            assert min((n.t for n in line), default=0) >= (0 if pass_i else -band.intro * band.k * band.tune.bar)
            if part == "melody":  # one bow, one breath: a note ends where the next begins
                assert all(a.end <= b.t + 0.5 for a, b in zip(line, line[1:]) if b.t - a.t > EPS)


@every_one
def test_a_seed_has_one_performance_and_each_time_through_is_another(name):
    one, same, other = band_of(name, 1), band_of(name, 1), band_of(name, 2)
    assert [one.lines(i) for i in range(4)] == [same.lines(i) for i in range(4)] != [other.lines(i) for i in range(4)]
    turn = len(getattr(one, "ROUND", (0,)))
    assert one.lines(0) != one.lines(turn)


@every_one
def test_the_band_stops_where_it_says(name, monkeypatch):
    """The guitar's strokes and the bass: none begins there, and none rings on through it."""
    monkeypatch.setattr(samples, "LOADED", set(samples.SAMPLES))
    s, clock = MOODS[name], Clock()
    c = Conductor(clock, random.Random(3))
    c.apply(s)
    c.reset()  # as the page starts it: with the introduction
    t = tunes.ARRANGED[name]
    beat = bar_seconds(s["shape"]["tempo"], t.metre) / t.metre / t.k
    before = c.band.intro * t.k * t.metre * beat
    run(c, clock, before + 2 * t.melody.beats * beat + 3)
    assert c.error is None, c.error
    first = min(n[0] for n in clock.notes)
    silent = [x / 2 for x in range(2 * t.melody.beats) if c.band.silent(0, x / 2)]
    rhythm = [n for n in clock.notes if n[1] // 100 == samples.BASS // 100 or (n[1] // 100 == samples.SAID // 100 and int(n[4 + 1]) == 2)]
    assert len(rhythm) > 200
    if silent:
        a, b = first + before + silent[0] * beat, first + before + t.melody.beats * beat - 0.1  # (the stroke up comes before the bar)
        assert not [n for n in rhythm if a + 0.02 < n[0] < b] and not [n for n in rhythm if n[0] <= a and n[0] + n[2] > a + 2 * beat]


def test_a_genre_needs_a_chart_of_its_own():
    """Else it would be taken for the tune as it was."""
    was = dict(tunes.ARRANGED), dict(genres.GENRES)
    try:
        with pytest.raises(ValueError, match="one other chord is enough"):
            genres.add(genres.Genre("same", "", lambda t: genres.replace(t, name="Mode Collapse, same", genre="same"), genres.Band, ()), "Mode Collapse")
    finally:
        genres.GENRES.clear(), genres.GENRES.update(was[1])
    assert tunes.ARRANGED == was[0]


def test_only_a_genre_s_band_has_its_patterns():
    assert {p for part in ("chords", "bass", "pulse") for p in PATTERNS[part] if p in OF_BANDS} == set(OF_BANDS)
    assert {n for n, s in MOODS.items() if set(s["beat"].values()) & set(OF_BANDS)} == set(tunes.ARRANGED)


# from three into four

def test_a_waltz_goes_into_four():
    """Bar by bar: what begins a bar still does, the long notes a beat longer, and the run goes on with its figure of three."""
    three, four = tunes.TUNES["Mode Collapse"].melody, genres.in_four(tunes.TUNES["Mode Collapse"].melody)
    assert (four.bar, four.bars, four.beats) == (4, 32, 128) and genres.in_four(four) is four
    tops = lambda t: [(int(n.t // t.bar), n.midi) for n in t.melody if n.t % t.bar == 0 and n.dur >= 1]
    assert tops(three) == tops(four)
    long = [(a.dur, b.dur) for a, b in zip([n for n in three.melody if n.dur >= 3], [n for n in four.melody if n.dur >= 4])]
    assert long and all(b - a in (1, 2) for a, b in long)
    run_ = [n for n in four.melody if 8 <= n.t < 16]
    assert [n.t for n in run_] == [8 + i / 2 for i in range(16)] and genres.figure([n.midi for n in run_[:15]]) == 3
    after = next(n for n in four.melody if n.t >= 16)
    assert run_[-1].midi == after.midi - 1


# a guitarist's hand

def test_a_closed_chord_can_be_held_and_says_what_it_is():
    for root in range(12):
        for kind in ([0, 3, 7, 9], [0, 4, 7, 10], [0, 3, 6, 10], [0, 4, 7, 9], [0, 4, 7, 10, 1], [0, 3, 7, 10], [0, 4, 7, 11]):
            pcs = tuple((root + i) % 12 for i in kind)
            notes = genres.closed_shape(pcs)
            assert len(notes) == 4 and notes == sorted(notes) and notes[0] % 12 == root and {n % 12 for n in notes} <= set(pcs)
            assert pcs[1] in {n % 12 for n in notes} and any(n % 12 in pcs[2:] and (n - root) % 12 in (6, 9, 10, 11) for n in notes)
            strings = [n - s for n, s in zip(notes[1:], music.GUITAR[2:5])]
            assert max(strings) - min(strings) <= 3 and min(strings) > 0


# gypsy jazz

def test_gypsy_jazz_has_the_chords_that_it_says():
    t = tunes.ARRANGED["Mode Collapse, gypsy jazz"]
    assert bar_seconds(t.tempo, 4) / t.k == pytest.approx(1.2) == bar_seconds(tunes.TUNES["Mode Collapse"].tempo, 3)
    names = [e["chord"] for e in t.loop]
    assert names[0] == "i6" and {"V7", "♭VI7", "iiø", "V7♭9", "iv6"} <= set(names) and "i" not in names and 1 not in names


def test_the_two_guitars_and_the_fiddle_take_turns():
    band = band_of("Mode Collapse, gypsy jazz")
    assert [band.who(i) for i in range(4)] == ["tune", "guitar", "fiddle", "tune"]
    body = lambda line: [n for n in line if 0 <= n.t < band.stop()]
    lead, second = body(band.lines(1)[0]), body(band.lines(1)[1])
    assert len(second) > 80 and not lead
    lead, second = body(band.lines(2)[0]), body(band.lines(2)[1])
    assert len(lead) > 80 and not second


# what genres.md says

def test_the_small_genre_in_the_guide_is_one():
    said = (ROOT / "genres.md").read_text(encoding="utf-8")
    code = re.search(r"```python\n(.*?)```", said, re.S)[1]
    was = dict(tunes.ARRANGED), dict(genres.GENRES)
    module = types.ModuleType("ambient.ballad")
    module.__package__ = "ambient"
    sys.modules["ambient.ballad"] = module
    try:
        exec(compile(code, "genres.md", "exec"), module.__dict__)
        t = tunes.ARRANGED["Mode Collapse, ballad"]
        genre = genres.of(t)
        assert set(genre.preset[-1]["beat"].values()) <= set(OF_BANDS)
        slots = music.preset_slots(t.scale)
        chords = [tuple(harmony.build("A", slots, e["chord"], 3, True, random.Random(0))) for e in t.loop for _ in range(round(e["beats"] * t.k))]
        band = genre.band(t.in_key("A", breaks.IDIOMS["Fiddle"]), chords, [frozenset()] * len(chords), 1.0, 1, t.k)
        lead, second = band.lines(0)
        assert [(n.t, n.midi) for n in lead] == [(n.t, n.midi) for n in band.tune.melody]
        assert len(second) > 5 and all(n.midi % 12 in band.chord_at(n.t) for n in second)
    finally:
        del sys.modules["ambient.ballad"]
        tunes.ARRANGED.clear(), tunes.ARRANGED.update(was[0])
        genres.GENRES.clear(), genres.GENRES.update(was[1])
    for name in re.findall(r"`(\w+(?:\.\w+)?)`", said.partition("## A small one")[0]):
        owner, _, what = name.rpartition(".")
        if owner == "HotClub" or name in ("arrange", "pompe", "swing_bass", "chart", "CELLS", "solo", "PRESET", "in_four"):
            assert hasattr(gypsy.HotClub if owner else gypsy, what), name


def test_a_note_due_at_a_cut_is_in_one_piece_only(monkeypatch):
    """tools/hear.py: a note's time is a sum of steps and can miss the cut by a hair. It is the first of what begins there."""
    pytest.importorskip("numpy")
    monkeypatch.syspath_prepend(str(ROOT / "tools"))
    from hear import between

    at = [0.0]
    for _ in range(19):
        at.append(at[-1] + 0.1)
    assert at[10] < 1.0
    did = {"notes": [[t, 1, 0.1] for t in at], "parts": ["bass"] * 20, "sets": []}
    for a, b in ((0.0, 1.0), (1.0, 2.0)):
        piece = between(did, a, b)["notes"]
        assert len(piece) == 10 and piece[0][0] == 0.0
