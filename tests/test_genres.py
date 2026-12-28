"""Tunes in other genres (ambient/genres.py, gypsy.py, tango.py, dub.py, bossa.py and acid.py; genres.md): what has to be so in any of them, and in these."""

import math
import random
import re
import sys
import types
from pathlib import Path

import pytest

from ambient import acid, bossa, breaks, dub, evolve, genres, gypsy, harmony, music, samples, tango, tunes, voices
from ambient.conductor import BAND_BASS, BAND_CHORDS, BAND_DRUMS, KITS, Conductor, bar_seconds
from ambient.engine import ORC, Engine
from ambient.genres import EPS, OWN, TOLD, Desk, Turn
from ambient.sounds import OF_BANDS, PATTERNS, instr
from ambient.state import MOODS, merge

from playing import Clock, play, run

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
    """The chords' strokes and the bass, recorded or not: none begins there, and none rings on through it."""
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
    models = [instr(part, s["layers"][part]["voice"]) for part in ("bass", "pad")]  # of a voice that is not recorded
    rhythm = [n for n in clock.notes if n[1] in models or n[1] // 100 == samples.BASS // 100 or (n[1] // 100 == samples.SAID // 100 and int(n[4 + 1]) == 2)
              or int(n[1]) in TOLD.values() and int(n[4 + 1]) == 3]
    assert len(rhythm) > 200
    if silent:
        a, b = first + before + silent[0] * beat, first + before + t.melody.beats * beat - 0.1  # (the stroke up comes before the bar)
        assert not [n for n in rhythm if a + 0.02 < n[0] < b] and not [n for n in rhythm if n[0] <= a and n[0] + n[2] > a + 2 * beat]


@every_one
@pytest.mark.parametrize("family", music.FAMILIES)
def test_it_is_tuned_as_the_scale_is(name, family, monkeypatch):
    """What the wheel shows is what the band plays, the notes from outside the scale too. (It used to be in equal steps whatever the scale was.)"""
    monkeypatch.setattr(samples, "LOADED", set(samples.SAMPLES))
    s = MOODS[name]
    c, notes = play(merge(s, {"tones": music.default_tones(music.slots_of(s["tones"]), family)}), 60)
    said = {(e["slot"], e["pitch"]) for e in c.events if "pitch" in e}
    assert len(said) >= 7 and all((pitch == "ET") == (family == "equal") for slot, pitch in said if slot)
    pitched = [n for n in notes if n[1] // 100 in (samples.SAID // 100, samples.BASS // 100) or int(n[1]) in TOLD.values()]
    offered = {round(music.pitch_cents(slot, p), 1) for slot in range(12) for p in music.offered(slot) if (p == music.ET) == (family == "equal") or not slot}
    home = music.hz(music.KEYS.index(s["key"]))
    assert len(pitched) > 200 and {round(1200 * math.log2(n[3] / home) % 1200, 1) % 1200 for n in pitched} <= offered


@every_one
def test_its_band_has_its_lines_on_any_scale(name):
    """One with gaps is no obstacle: a search for the scale's next note that ended too soon has silenced a whole time through."""
    for scale in music.SCALES:
        c = Conductor(Engine(), random.Random(1))
        c.apply(merge(MOODS[name], {"scale": scale}))
        assert all(any(c.band.lines(i)) for i in range(6)), scale


@every_one
def test_its_band_plays_with_the_others_patterns_too(name):
    """Whoever picks another genre's by hand hears something, from the introduction to the second time round."""
    for i in range(3):
        beat = {part: list(those)[i % len(those)] for part, those in (("chords", BAND_CHORDS), ("bass", BAND_BASS), ("drums", BAND_DRUMS))}
        c, notes = play(merge(MOODS[name], {"beat": beat}), 75)
        assert sum(e["kind"] == "stab" for e in c.events) > 20, beat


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
    assert {p for part in ("drums", "chords", "bass", "pulse") for p in PATTERNS[part] if p in OF_BANDS} == set(OF_BANDS)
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


# tango

TANGO = "Mode Collapse, tango"
at_all = pytest.mark.parametrize("seed", range(3))


def performed(seconds, seed=1, name=TANGO, **change):
    """What the band sends from the first note of its introduction, recordings and all: [(s, part, s long, Hz)], and the conductor."""
    s, clock = MOODS[name], Clock()
    c = Conductor(clock, random.Random(seed))
    c.apply(s)
    c.reset()
    run(c, clock, seconds)
    assert c.error is None, c.error
    first = min(n[0] for n in clock.notes)
    part = lambda n: "bass" if n[1] // 100 == samples.BASS // 100 else ("melody", "pulse", "pad", "bass")[int(n[5])]
    return c, sorted((n[0] - first, part(n), n[2], n[3]) for n in clock.notes)


def test_a_tango_has_the_chords_and_the_pace_that_it_says():
    t = tunes.ARRANGED[TANGO]
    assert bar_seconds(t.tempo, 4) == pytest.approx(240 / 126) and t.k == 1 and t.swing == 0
    bars = [e["chord"] for e in t.loop for _ in range(round(e["beats"] / 4))]
    assert bars == ["i"] * 3 + ["II7♭9"] + ["V7"] * 4 + ["i"] * 3 + ["II7♭9"] + ["V7"] * 3 + ["I7"] + \
        ["iv"] * 3 + ["V7♭9"] + ["i"] * 4 + ["iv"] * 3 + ["iiø"] + ["V7"] * 2 + ["i", "V7"]


def test_a_waltz_s_run_is_three_three_and_two():
    """Every bar of a run begins with the figure and has it twice; the last two notes go on with it, or lead on."""
    m = tunes.ARRANGED[TANGO].melody
    runs = {int(n.t // 4) for s, r in genres.stretches(m.melody, 4) if r for n in s}
    assert sorted(runs) == [2, 3, 10, 11, 18, 19, 22, 23, 26, 27]
    for bar in runs:
        own = [n.midi for n in m.melody if 4 * bar <= n.t < 4 * bar + 4]
        assert len(own) == 8 and own[:3] == own[3:6]
        assert own[6:] == own[:2] if bar + 1 in runs else abs(own[7] - next(n.midi for n in m.melody if n.t >= 4 * bar + 4)) <= 2
    was = tunes.TUNES["Mode Collapse"].melody  # and the long notes begin the bars that they did
    tops = lambda t: [(int(n.t // t.bar), n.midi % 12) for n in t.melody if n.t % t.bar == 0 and n.dur >= 1]
    assert tops(was) == tops(m)


@at_all
def test_somebody_has_the_tune_each_time_round(seed):
    """The fiddle; the bandoneon, and then the fiddle on its low strings; the fiddle again, to the two strokes."""
    band, turn = band_of(TANGO, seed), 64
    there = lambda line, n, up: any(m.midi == n.midi + up and abs(m.t - n.t) < EPS for m in line)
    for pass_i in range(6):
        lead, second = band.lines(pass_i)
        for n in band.tune.melody:
            if band.silent(pass_i, n.t):
                continue
            line, up = {"fiddle": (lead, 0), "bandoneon": (second, 0) if n.t < turn else (lead, -12), "everyone": (lead, 0)}[band.who(pass_i)]
            assert there(line, n, up), (pass_i, n)


@pytest.mark.parametrize("key", music.KEYS)
def test_in_every_key_the_two_of_them_stay_within_reach(key):
    """Neither goes under the fiddle's lowest string: where a key has no room for the tune an octave lower, it is left where it is."""
    c = Conductor(Engine(), random.Random(1))
    c.apply(merge(MOODS[TANGO], {"key": key}))
    for pass_i in range(3):
        assert all(tango.LOWEST <= n.midi <= 88 for line in c.band.lines(pass_i) for n in line), pass_i


@at_all
def test_the_bass_and_the_guitar_have_one_rhythm(monkeypatch, seed):
    """Whatever a bar has, both have it: they strike on the same beats."""
    monkeypatch.setattr(samples, "LOADED", set(samples.SAMPLES))
    c, notes = performed(4 * 32 * 60 / 126 * 3 + 12, seed)
    beat, seen = 60 / 126, set()
    for bar in range(-4, 95):
        pass_i, t = divmod(4 * bar, 128) if bar >= 0 else (0, 4 * bar)
        feel, a = c.band.feel(pass_i, t), (4 * bar + 16) * beat
        if feel == "bordoneo" or c.band.silent(pass_i, t):
            continue
        struck = {part: {round(2 * (s - a) / beat) / 2 for s, p, *_ in notes if p == part and a - 0.03 < s < a + 3.6 * beat} for part in ("bass", "pad")}
        assert struck["bass"] == struck["pad"] == {b for b, *_ in tango.FEELS[feel]}, (bar, feel, struck)
        seen.add(feel)
    assert seen == set(tango.FEELS) - {"bordoneo"}


def test_a_tango_ends_with_two_strokes_and_a_bar_of_nothing(monkeypatch):
    monkeypatch.setattr(samples, "LOADED", set(samples.SAMPLES))
    beat = 60 / 126
    c, notes = performed((16 + 3 * 128 + 8) * beat + 3)
    end = (16 + 2 * 128 + 120) * beat  # the last bar but one of the third time
    strokes = [s for s, *_ in notes if end - 0.02 < s < end + 7.9 * beat]
    assert {round((s - end) / beat, 1) for s in strokes} == {0, 1, 3}
    assert all(s + long < end + 4.1 * beat for s, _, long, _ in notes if s < end + 4 * beat)
    after = end + 8 * beat
    assert {part for s, part, *_ in notes if after - 0.02 < s < after + beat} == {"melody", "pad", "bass"}  # and round again


def test_the_introduction_has_the_chords_that_the_tune_ends_with():
    clock = Clock()
    c = Conductor(clock, random.Random(1))
    c.apply(MOODS[TANGO])
    c.reset()
    run(c, clock, 10)
    chords = [e["prog"][e["pos"]] for e in c.events if e["kind"] == "chord"]
    assert chords[:4] == ["V7", "i", "V7", "i"]
    c.apply(MOODS["Mode Collapse, gypsy jazz"])
    c.reset()
    assert not c.over_the_end()


def test_evolve_leaves_a_band_its_own():
    """What one genre's band has is not for a preset that has no band, nor for another genre's."""
    for name in ("Dawn", "Mode Collapse", "Mode Collapse, gypsy jazz", TANGO, DUB, BOSSA, ACID):
        s, rng = MOODS[name], random.Random(3)
        own = genres.of(tunes.playing(s))
        for part, theirs in (("chords", ("La pompe", "Marcato", "Skank", "Bossa nova", "Acid techno")),
                             ("bass", ("Swing two", "Marcato", "Riddim", "Bossa nova", "Acid techno")), ("drums", ("Riddim", "Bossa nova", "Acid techno"))):
            met = {evolve._move(f"beat.{part}", s, rng, 0.5)[0]["beat"][part] for _ in range(300)} | {s["beat"][part]}
            assert met & set(OF_BANDS) == {p for p in theirs if own and OF_BANDS[p] == own.name}, (name, part)
        for part, voice, whose in (("pulse", "Harmonica", TANGO), ("melody", "Acid", ACID)):
            met = {evolve._layer(part, s, rng, 1.0)[0]["layers"][part].get("voice") for _ in range(300)} | {s["layers"][part]["voice"]}
            assert (voice in met) == (name == whose), (name, part)


def test_marcato_without_a_band(monkeypatch):
    """Another preset can have it, in three as well: a stroke on every beat."""
    from ambient.state import merge

    for name, metre in (("Mode Collapse", 3), ("Bluegrass", 4), ("Dawn", 4)):
        s = merge(MOODS[name], {"beat": {"bass": "Marcato", "chords": "Marcato"}, "layers": {"pad": {"voice": "Nylon guitar"}, "bass": {"voice": "Upright"}}})
        clock = Clock()
        c = Conductor(clock, random.Random(1))
        c.apply(s)
        run(c, clock, 12)
        assert c.error is None, c.error
        assert len({e["k"] for e in c.events if e["kind"] == "step"}) == 4 * metre and sum(e["kind"] == "stab" for e in c.events) >= 6


# dub

DUB = "Mode Collapse, dub"
SIXTEENTH = 0.2  # s; and half a beat of the tune's
parts_of = {name: {part: signs.replace(" ", "") for part, signs in mix.items()} for name, mix in dub.MIXES.items()}


def version(rounds=1.0, seed=1, **change):
    """What the band sends in so many rounds of its form, and the introduction: the conductor, and [(which sixteenth from the tune's first,
    part, instrument, s long, desk, its instrument's own values)]."""
    s, clock = merge(MOODS[DUB], change), Clock()
    c = Conductor(clock, random.Random(seed))
    c.apply(s)
    c.reset()
    run(c, clock, SIXTEENTH * (4 * 256 * rounds + 32) + 0.5)
    assert c.error is None, c.error
    first, out = min(n[0] for n in clock.notes), []
    part = {instr("pad", "Organ"): "organ", instr("bass", "Electric"): "bass", **{which: "drums" for which, *_ in KITS["Acoustic"].values()}}
    for at, which, long, *p in clock.notes:
        whose = part.get(which) or ("melody", "pulse")[int(p[2])]
        out.append(((at - first) / SIXTEENTH - 32, whose, which, long, Desk(*p[OWN:]) if len(p) > OWN else None, p[:OWN]))
    return c, sorted(out, key=lambda n: n[0])


def test_dub_has_the_chart_of_the_waltz_and_its_beat():
    """Two bars of the tune are one of the synth's, at 75 a minute: its beats go by as fast as they did."""
    t, was = tunes.ARRANGED[DUB], tunes.TUNES["Mode Collapse"]
    assert (t.metre, t.k, t.swing) == (4, 2, 0) and bar_seconds(t.tempo, 4) == pytest.approx(3.2) == 8 * bar_seconds(was.tempo, 3) / 3
    bars = lambda t: [e["chord"] for e in t.loop for _ in range(round(e["beats"] * t.k / t.metre))]
    assert bars(t) == bars(was) and len(bars(t)) == 32


def test_a_run_is_done_before_its_bars_are():
    """All of the waltz's notes, in order, over the same bars. Those of a run come one straight after another, and leave two beats."""
    three, four = tunes.TUNES["Mode Collapse"].melody, tunes.ARRANGED[DUB].melody
    assert (four.bar, four.bars) == (4, 32) and [n.midi % 12 for n in four.melody] == [n.midi % 12 for n in three.melody]
    pairs = lambda t: [int(n.t // (2 * t.bar)) for n in t.melody]
    assert pairs(four) == pairs(three)
    runs = [s for s, r in genres.stretches(four.melody, 4) if r]
    assert [s[0].t for s in runs] == [8, 40, 72, 88, 104]
    for s in runs:
        assert [n.t - s[0].t for n in s] == [i / 2 for i in range(12)] and [n.midi for n in s[:9]] == 3 * [n.midi for n in s[:3]]
        assert not [n for n in four.melody if s[0].t + 6 <= n.t < s[0].t + 8]


def test_the_echo_comes_back_after_as_long_as_the_figure_lasts():
    c = Conductor(Engine(), random.Random(1))
    c.apply(MOODS[DUB])
    figure = [n.t for n in c.band.tune.between(8, 9.5)]
    assert len(figure) == 3 and c.engine.channels["echo_s"] == pytest.approx(3 * SIXTEENTH) and c.engine.channels["echo_r"] == 2
    for name in ("Mode Collapse", TANGO, "Reggae"):  # and as it always did when something else follows
        c.apply(MOODS[name])
        assert c.engine.channels["echo_r"] == genres.Band.echo_right == 1.5
        c.apply(MOODS[DUB])


@at_all
def test_the_whole_tune_is_there_the_last_time_too(seed):
    """Up to its last note, which the echo has. (The first time: as in any genre.)"""
    band = band_of(DUB, seed)
    for pass_i in (0, 3, 4, 7):
        lead = [(n.t, n.midi, n.desk) for n in band.lines(pass_i)[0] if n.t >= 0]
        for n in band.tune.melody:
            assert any(t == n.t and midi == n.midi for t, midi, _ in lead), (pass_i, n)
    t, midi, desk = [n for n in lead if n[0] >= 120][-1]
    assert (t, midi) == (120, band.tune.melody[-1].midi) and desk.echo > 1 and not band.silent(3, 120) and band.silent(3, 121)


@at_all
@pytest.mark.parametrize("key", ("A", "E", "Ab"))
def test_the_tune_is_never_away_for_more_than_four_of_its_bars(key, seed):
    """The harmonica has it or, where the desk's table says so, the bass; and what is heard of it is in its own place."""
    c, notes = version(1.02, seed, key=key)
    tune, heard = c.band.tune.melody, []
    for pass_i in range(4):
        for n in tune:
            k = 256 * pass_i + 2 * n.t
            singers = ("melody", "bass") if parts_of[c.band.who(pass_i)]["bass"][int(n.t // 8)] == "t" else ("melody",)
            if any(p in singers and abs(at - k) < 0.3 and round(69 + 12 * math.log2(own[0] / 440)) % 12 == n.midi % 12
                   for at, p, _, _, _, own in notes if k - 1 < at < k + 1):
                heard.append(k)
    assert heard[0] == 0 and max(b - a for a, b in zip(heard, heard[1:])) <= 4 * 8


@at_all
def test_a_part_is_out_at_once_and_back_at_once(seed):
    """What the desk's table says of every two bars is so: who has nothing there strikes nothing, and does not ring on from before."""
    c, notes = version(1.0, seed)
    for pass_i, (name, mix) in enumerate(parts_of.items()):
        for part, signs in mix.items():
            who = {"tune": "melody", "chords": "organ"}.get(part, part)
            for i, sign in enumerate(signs):
                a = 256 * pass_i + 16 * i
                here = [n for n in notes if n[1] == who and a - 0.1 < n[0] < a + 15.9]
                assert bool(here) == (sign != "."), (name, part, i)
                if sign == ".":
                    assert not [n for n in notes if n[1] == who and n[0] < a - 0.1 and n[0] + n[3] / SIXTEENTH > a + 1], (name, part, i)
                if sign in "!e":
                    assert {round(n[0]) - a for n in here} <= ({0} if sign == "!" else {2, 6, 10, 14})
                    assert who in ("drums", "bass") or all(n[4].echo >= 1 for n in here)


@at_all
def test_the_drop_leaves_the_first_beat_empty(seed):
    """Kick and stick on the third beat of the tune's bars, together. Where the kick is on the first one too, it is lighter, or comes after a fill."""
    notes = version(0.25, seed)[1]
    of = lambda what: {round(n[0]) for n in notes if n[2] == KITS["Acoustic"][what][0] and n[5][2] == KITS["Acoustic"][what][4] and 0 <= n[0] < 96}
    kick, stick = of("kick"), of("rim")
    drops = {k for k in range(96) if k % 8 == 4}
    whole = {k for k in drops if k // 16 not in (3, 6)}  # two bars that end with a fill can lose their second one
    assert whole <= kick & stick and {k for k in kick if k % 4 == 0} - drops <= {0}


@pytest.mark.parametrize("key", music.KEYS)
def test_dub_in_every_key_stays_where_it_can_be_played(key):
    """The bass from its open E to the twelfth fret of its G, and its strong beats on the chord."""
    c = Conductor(Engine(), random.Random(1))
    c.apply(merge(MOODS[DUB], {"key": key}))
    band = c.band
    for pass_i in range(4):
        assert all(55 <= n.midi <= 88 for n in band.lines(pass_i)[0]) and all(40 <= n.midi <= 85 for n in band.lines(pass_i)[1]), pass_i
        for k in range(256):
            for midi, long, _, _ in band.strokes("bass", pass_i, k / 2):
                assert dub.LOWEST <= midi <= 55 and long > 0, (pass_i, k)
                if k % 16 in (0, 4, 8) and parts_of[band.who(pass_i)]["bass"][k // 16] != "t":
                    assert midi % 12 in band.chord_at(k / 2), (pass_i, k)


def test_every_note_says_how_it_goes_through_the_desk():
    c, notes = version()
    assert all(n[4] for n in notes) and all(n[4].cut in (0, dub.PLAIN["guitar"].cut, *dub.KNOB) for n in notes)
    for part in ("melody", "pulse", "organ", "drums"):  # each of them has strokes that are thrown, and others
        thrown = sum(n[4].echo >= 0.8 for n in notes if n[1] == part)
        assert 10 < thrown < 0.45 * sum(n[1] == part for n in notes), part
    assert not any(n[4].echo or n[4].cut for n in notes if n[1] == "bass")  # it stays dry, and has its bottom
    a = 2 * 256  # the bass has the tune, and the filter on the others comes down a place every two bars of it
    turned = [max(n[4].cut for n in notes if n[1] == "organ" and a + 16 * i <= n[0] + 0.1 < a + 16 * i + 16) for i in range(6)]
    assert turned == list(dub.KNOB[7:1:-1])


def test_the_page_sends_all_the_values_that_a_note_can_have():
    many = OWN + len(Desk())
    assert f"const VALUES = {many};" in (ROOT / "web" / "engine.js").read_text(encoding="utf-8")
    relayed = re.search(r"\ninstr 3 .*?schedule (.*?)\n", ORC.read_text(encoding="utf-8"), re.S)[1]
    assert [int(n) for n in re.findall(r"\bp(\d+)", relayed)] == list(range(4, 4 + 3 + many))  # its instrument, when, how long, and those


def test_nobody_else_touches_the_desk():
    """The notes of every preset but this one, and one that came after it, are as long as they were, and the echo is as it was."""
    for name in set(MOODS) - {DUB, ACID}:
        clock = Clock()
        c = Conductor(clock, random.Random(1))
        c.apply(MOODS[name])
        c.reset()
        run(c, clock, 6)
        assert c.error is None and all(len(n) <= 3 + OWN for n in clock.notes) and "echo_r" not in clock.channels, name


def test_the_last_stroke_is_left_to_the_echo():
    c, notes = version(1.05)
    end = 3 * 256 + 240
    stroke = [n for n in notes if end - 0.1 < n[0] < end + 0.5]
    assert {n[1] for n in stroke} == {"melody", "pulse", "organ", "bass", "drums"}
    assert all(n[4].echo >= 1 for n in stroke if n[1] in ("melody", "pulse", "organ")) and all(n[3] < 1 for n in stroke if n[1] != "drums")
    assert not [n for n in notes if end + 0.5 <= n[0] < 4 * 256 - 0.1]
    assert {n[1] for n in notes if 4 * 256 - 0.1 < n[0] < 4 * 256 + 4} == {"melody", "pulse", "organ", "bass", "drums"}  # and round again


def test_the_riddim_without_a_band():
    """Another preset can have it, in three as well: the drop, a line for the bass, chords between the beats, all by the desk's usual ways."""
    for name, metre in (("Mode Collapse", 3), ("Bluegrass", 4), ("Reggae", 4)):
        s = merge(MOODS[name], {"beat": {"drums": "Riddim", "bass": "Riddim", "chords": "Skank"}, "layers": {
            "pad": {"voice": "Organ"}, "bass": {"voice": "Electric"}, "drums": {"voice": "Acoustic", "level": 0.6}}})
        c, notes = play(s, 14)
        assert len({e["k"] for e in c.events if e["kind"] == "step"}) == 4 * metre
        for which in (91, 96, instr("pad", "Organ"), instr("bass", "Electric")):
            assert sum(n[1] == which for n in notes) >= 6, (name, which)
        assert all(len(n) <= 3 + OWN for n in notes)


def test_the_text_says_what_the_desk_does(monkeypatch):
    """tools/see.py: thrown into the echo, splashed in the reverb, cut; and a kick that is tuned up is a tom."""
    pytest.importorskip("numpy")
    monkeypatch.syspath_prepend(str(ROOT / "tools"))
    import see

    assert [see.way([]), see.way([1, 0.2, 0.1, 400]), see.way([1, 0, 1, 0]), see.way([1, 1.6, 1, 2000])] == ["", "", "~", "~*/2k"]
    assert [see.drum(91, 0.5, 0.4, 0.28, 58), see.drum(91, 0.5, 0.4, 0.28, 128.0, 0, 0, 0, 1, 0, 1, 0)] == ["kick", "tom~"]


# bossa nova

BOSSA = "Mode Collapse, bossa nova"
BEAT = 60 / 132  # s
OF_KIT = {which: what for what, (which, *_) in KITS["Acoustic"].items() if what not in ("clap", "ohat")}


def group(beats, seed=1, **change):
    """What the band sends in so many beats of the tune, and the introduction: the conductor, and [(which beat from the tune's first, part or drum,
    beats long, MIDI number, the note's own values)]."""
    s, clock = merge(MOODS[BOSSA], change), Clock()
    c = Conductor(clock, random.Random(seed))
    c.apply(s)
    c.reset()
    run(c, clock, (32 + beats) * BEAT)
    assert c.error is None, c.error
    first, out = min(n[0] for n in clock.notes if n[2] > 1.2 * BEAT), []  # (the thumb is on the beat, the fingers a hair before it)
    for at, which, long, *p in clock.notes:
        low = which // 100 == samples.BASS // 100 or which == instr("bass", "Upright")
        part = OF_KIT.get(which) or ("bass" if low else ("melody", "pulse", "pad", "bass")[int(p[2])])
        out.append(((at - first) / BEAT - 32, part, long / BEAT, None if which in OF_KIT else round(69 + 12 * math.log2(p[0] / 440)), p))
    return c, sorted(out, key=lambda n: n[0])


@pytest.fixture
def recorded(monkeypatch):
    monkeypatch.setattr(samples, "LOADED", set(samples.SAMPLES))


def test_bossa_nova_has_the_chords_and_the_pace_that_it_says():
    """A chord to a bar, and in one that lasts a note that goes down by half steps while the others stay."""
    t = tunes.ARRANGED[BOSSA]
    assert (t.metre, t.k, t.swing) == (4, 1, 0) and bar_seconds(t.tempo, 4) == pytest.approx(240 / bossa.BPM) and {e["beats"] for e in t.loop} == {4}
    assert " ".join(e["chord"] for e in t.loop) == (
        "i imaj7 i7 i6 V9 V7♭9 V7 ♭II9 i7 i6 i6 II7♭9 V9 V7♭9 V7 I7♭9 iv ivmaj7 iv7 iv6 i7 i6 i6 ♯IV9 iv7 iv6 iv6 iiø V9 V7♭9 V7 ♭II9")
    slots = music.preset_slots(t.scale)
    pcs = [harmony.build("A", slots, e["chord"], 3, True, random.Random(0)) for e in t.loop]
    for bar, moves in ((0, (9, 8, 7, 6)), (4, (6, 5, 4)), (16, (2, 1, 0, 11))):
        its = [set(p) for p in pcs[bar:bar + len(moves)]]
        assert all(note in now for note, now in zip(moves, its)) and len(set.intersection(*its)) >= 2


def test_a_waltz_s_beats_go_where_the_stick_falls():
    """Two of its bars to two of these: all of its notes, in order. A run in threes has them on the first four strokes, and is still on the last."""
    three, four = tunes.TUNES["Mode Collapse"].melody, tunes.ARRANGED[BOSSA].melody
    assert (four.bar, four.bars) == (4, 32) and [n.midi % 12 for n in four.melody] == [n.midi % 12 for n in three.melody]
    pairs = lambda t: [int(n.t // (2 * t.bar)) for n in t.melody]
    assert pairs(four) == pairs(three) and bossa.into_four(four) is four
    for a in {8 * i for i in pairs(four)}:
        inside = [n for n in four.melody if a <= n.t < a + 8]
        if len(inside) < 12:
            assert {n.t - a for n in inside if n.dur >= 1.5} <= set(bossa.STICK), a
            continue
        assert [n.t - a for n in inside[::3]] == list(bossa.STICK[:4]) and [n.midi for n in inside] == 4 * [n.midi for n in inside[:3]]
        assert all(b.t - a_.t == 0.5 for i, (a_, b) in enumerate(zip(inside, inside[1:])) if i % 3 < 2)
    assert sum(len([n for n in four.melody if a <= n.t < a + 8]) == 12 for a in range(0, 128, 8)) == 5


@at_all
def test_the_flute_has_the_whole_tune_the_last_time_too_in_its_own_time(seed):
    """In order, no note more than a beat from its place, and the run that they all stop for just as it is written."""
    band = band_of(BOSSA, seed)
    assert [band.who(i) for i in range(4)] == ["flute", "vibes", "free", "flute"] and band.stop == 104
    for pass_i in (0, 2, 3, 5):
        lead, tune = band.lines(pass_i)[0], band.tune.melody
        assert [n.midi for n in lead] == [n.midi for n in tune] and [n.t for n in lead] == sorted(n.t for n in lead)
        away = [n.t - m.t for n, m in zip(lead, tune)]
        assert all(abs(x) <= 1 for x in away) and all(x == 0 for x, m in zip(away, tune) if 104 <= m.t < 112)
        assert ({-0.5, 0.5, 1} <= set(away)) if band.who(pass_i) == "free" else set(away) <= {0, -0.5}
        assert all(n.dur <= 5 and n.vibrato == (8 if m.dur >= 4 and band.who(pass_i) == "free" else 0) for n, m in zip(lead, tune))


@at_all
def test_the_vibes_keep_what_the_tune_cannot_do_without(seed):
    """Its long notes in their places, or half a beat early; of a run's twelve notes five or six; and what is between the two."""
    band = band_of(BOSSA, seed)
    second = band.lines(1)[1]
    for n in band.tune.melody:
        if not any(a <= n.t < a + 8 and runs for a, _, runs in band.phrases):
            assert any(m.midi == n.midi and m.t - n.t in ((0, -0.5) if n.dur >= 4 else (0,)) for m in second), n
    ways = [tuple(m.t - a for m in second if a <= m.t < a + 7) for a, _, runs in band.phrases if runs]
    assert len(ways) == 5 and len(set(ways)) == 3 and all(5 <= len(w) <= 6 for w in ways) and all(a != b for a, b in zip(ways, ways[1:]))
    assert [(n.t, n.midi) for n in band.lines(1)[0]] == [(121, band.tune.melody[-1].midi)]  # the flute takes over the last one


def test_the_listener_says_how_much_of_the_tune_bossa_nova_keeps():
    """The page's control "The tune". At the top all of it is there every time, in its place; at the bottom the flute goes its own way at once."""
    for pull, free in ((1.0, (False, False)), (0.75, (False, True)), (0.2, (True, True))):
        band = band_of(BOSSA)
        band.pull = pull
        tune, away = band.tune.melody, [[n.t - m.t for n, m in zip(band.lines(i)[0], band.tune.melody)] for i in (0, 2)]
        assert tuple(any(x > 0 for x in its) for its in away) == free and all(-0.5 <= x <= 1 for its in away for x in its)
        missing = {(n.t, n.midi) for n in tune if not any(m.midi == n.midi and m.t - n.t in (0, -0.5) for m in band.lines(1)[1])}
        assert (not missing) == (pull > 0.9)


def test_the_line_inside_the_chords_goes_down():
    """The last time the vibes bring it out: one of the chord's notes, half a beat before its bar, and mostly a half step or two under the last."""
    band = band_of(BOSSA)
    line = band.lines(2)[1]
    assert [n.t for n in line] == [t - 0.5 for t in range(32, 104, 4)] and all(n.midi % 12 in band.chord_at(n.t + 0.5) for n in line)
    steps = [b.midi - a.midi for a, b in zip(line, line[1:])]
    assert sum(s in (-1, -2) for s in steps) >= 11 and max(line, key=lambda n: n.midi).midi < min(n.midi for n in band.tune.melody)


@at_all
def test_the_guitar_plays_between_the_beats_and_has_the_next_chord_first(recorded, seed):
    """Its fingers, three strings at a time. The thumb is on 1 and 3, and only while there is no bass."""
    c, notes = group(3 * 128, seed)
    pad = [n for n in notes if n[1] == "pad" and n[0] < 3 * 128 - 0.6]
    low = lambda n: n[2] > 1.2
    strokes = {}
    for n in pad:
        if not low(n):
            strokes.setdefault(round(2 * n[0]) / 2, []).append(n)
    assert all(len(s) == 3 and max(n[0] for n in s) - min(n[0] for n in s) < 0.01 and all(n[2] < 0.8 for n in s) for s in strokes.values())
    between = sum(t % 1 == 0.5 for t in strokes)
    assert between > len(strokes) - between and not any(t % 4 == 2 for t in strokes)  # (never on 3, where the low note is hardest)
    slots = c.band.chords
    early = [t for t in range(8, 3 * 128, 8) if t - 0.5 in strokes]
    assert len(early) == 46 and all({n[3] % 12 for n in strokes[t - 0.5]} <= set(slots[t % 128]) for t in early)  # (not for the one they stop on)
    thumb, bass = {round(n[0]) for n in pad if low(n)}, {round(2 * n[0]) / 2 for n in notes if n[1] == "bass"}  # on which beats
    assert thumb == {t for t in range(-32, 384, 2) if t < 32 or t >= 256 + 112} and not thumb & bass
    assert {t for t in range(32, 256 + 105, 2)} >= {t for t in bass if t % 2 == 0} and len(bass) > 150


@pytest.mark.parametrize("bass", ["Upright", "Off"])
def test_the_low_notes_keep_off_the_half_step_under_the_tune(recorded, bass):
    """The second one in a bar, the bass's or the thumb's, is the chord's fifth. But over E flat 9 the tune has a B: there it is the root again."""
    c, notes = group(3 * 128, layers={"bass": {"voice": bass}})
    low = {round(n[0]): n[3] % 12 for n in notes if n[0] > 0 and round(n[0]) % 4 == 2 and (n[1] == "bass" or n[1] == "pad" and n[2] > 1.2)}
    assert len(low) == 94 and not any((pc + 1) % 12 in c.band.sings(t % 128) for t, pc in low.items())
    assert [low[t] for t in (94, 222, 350)] == [3, 3, 3] and sum(pc == c.band.chords[t % 128][2] for t, pc in low.items()) == 91


@at_all
def test_everyone_stops_for_the_run_and_the_stick_has_the_last_word(recorded, seed):
    c, notes = group(3 * 128 + 40, seed)
    a = 256 + 104
    together = {part for t, part, *_ in notes if abs(t - a) < 0.1}
    assert together == {"melody", "pad", "bass", "snare", "rim"}
    during = [n for n in notes if a + 0.2 < n[0] < a + 7.4]
    assert [n[1] for n in during if n[1] != "melody"] == ["rim"] and next(n[0] for n in during if n[1] == "rim") == pytest.approx(a + 6.5, abs=0.01)
    assert sum(n[1] == "melody" for n in during) == 11
    assert all(t + long < a + 1 for t, part, long, *_ in notes if t < a + 0.2 and part in ("pad", "bass", "pulse"))
    after = {part for t, part, *_ in notes if a + 7.4 < t < 3 * 128 + 31.9}  # and it ends as it began
    assert after == {"pad", "melody"}


def test_the_kit_comes_in_a_part_at_a_time_and_has_no_kick(recorded):
    c, notes = group(3 * 128)
    first = {part: min(round(n[0]) for n in notes if n[1] == part) for part in ("pad", "melody", "bass", "snare", "rim")}
    assert first == {"pad": -32, "melody": 0, "bass": 32, "snare": 64, "rim": 128} and not any(n[1] in ("kick", "hat") for n in notes)
    assert {round(2 * n[0]) / 2 % 8 for n in notes if n[1] == "rim"} == set(bossa.STICK)
    assert {round(2 * n[0]) for n in notes if n[1] == "snare" and n[0] < 231.9} == set(range(128, 464))


@pytest.mark.parametrize("key", music.KEYS)
def test_bossa_nova_in_every_key_stays_where_it_can_be_played(recorded, key):
    """The bass from its open E to the G string's first, the guitar from its low E to the fifth fret of its high one, and the vibes from their F."""
    c, notes = group(3 * 128 + 8, key=key)
    reach = {"melody": (55, 88), "pulse": (53, 88), "pad": (40, 69), "bass": (28, 44)}
    for part, (lo, hi) in reach.items():
        its = [n[3] for n in notes if n[1] == part]
        assert its and lo <= min(its) and max(its) <= hi, (part, min(its), max(its))


def test_a_chord_that_comes_early_is_tuned_as_itself(recorded):
    """Over B7 the F sharp is the B's pure fifth, 27/16. Half a beat before that chord the guitar has it already, and over Am6 an F sharp is 5/3."""
    early, late = set(), set()
    for seed in range(6):
        c, notes = group(3 * 128, seed, family="just")
        for t, part, _, midi, values in notes:
            if part == "pad" and midi % 12 == 6 and 43.3 < t % 128 < 47:
                (early if t % 128 < 43.8 else late).add(round(1200 * math.log2(values[0] / 440) % 1200))
    assert early == late == {906}


def test_a_flute_can_be_told_how_to_play():
    """How soon a note speaks, its vibrato in cents and where it stands. A line that says nothing has the flute that there always was."""
    c, notes = group(40)
    said = [n[4] for n in notes if n[1] == "melody"]
    assert said and all(len(p) == OWN and 0.02 < p[3] <= 0.12 and p[4] == 0 and p[5] == 0.45 for p in said)
    speaks = {part: [n[4][3] for n in notes if n[1] == "melody" and a - 0.1 < n[0] < b] for part, a, b in (("held", 0, 7), ("run", 8, 14))}
    assert max(speaks["run"]) < 0.05 < min(speaks["held"])
    c, notes = play(merge(MOODS["Dawn"], {"layers": {"melody": {"voice": "Flute"}}}), 60)
    flute = [n for n in notes if n[1] == instr("melody", "Flute")]
    assert flute and all(not any(n[6:]) for n in flute)


@pytest.mark.parametrize("name", [n for n in tunes.ARRANGED if n not in (DUB, "Mode Collapse, acid techno")])  # (which has no chords for two minutes)
def test_a_voice_that_is_held_plays_a_band_s_chords_too(name):
    """It is told how soon it is there. It used to swell for two seconds, and so was never heard."""
    c, notes = play(merge(MOODS[name], {"layers": {"pad": {"voice": "Warm"}}}), 20)
    pad = [n for n in notes if n[1] == instr("pad", "Warm")]
    assert len(pad) > 40 and all(n[5] < 0.01 for n in pad)


def test_bossa_nova_without_a_band():
    """Another preset can have it, in three as well, and with no bass the guitar's thumb plays."""
    for name, metre in (("Mode Collapse", 3), ("Bluegrass", 4), ("Dawn", 4)):
        for bass in ("Upright", "Off"):
            s = merge(MOODS[name], {"beat": {"drums": "Bossa nova", "bass": "Bossa nova", "chords": "Bossa nova"}, "layers": {
                "pad": {"voice": "Nylon guitar"}, "bass": {"voice": bass}, "drums": {"voice": "Acoustic", "level": 0.6}}})
            c, notes = play(s, 16)
            assert len({e["k"] for e in c.events if e["kind"] == "step"}) == 4 * metre and sum(e["kind"] == "stab" for e in c.events) >= 12
            hz = [n[3] for n in notes if n[1] == instr("pad", "Nylon guitar")]
            assert (min(hz) < 130) == (bass == "Off"), (name, bass)
            assert sum(n[1] == KITS["Acoustic"]["rim"][0] for n in notes) >= 6 and not any(n[1] == KITS["Acoustic"]["kick"][0] for n in notes)


def test_the_tool_says_who_has_the_lead(monkeypatch):
    """tools/hear.py sorts the notes into parts. A band's lead is one of them, whether or not its voice is a recording."""
    pytest.importorskip("numpy")
    monkeypatch.syspath_prepend(str(ROOT / "tools"))
    from hear import played

    monkeypatch.setattr(samples, "LOADED", set(samples.LOADED))
    did = played(MOODS[BOSSA], 18)
    assert {part for part, n in zip(did["parts"], did["notes"]) if n[1] == instr("melody", "Flute")} == {"melody"}
    assert {part for part, n in zip(did["parts"], did["notes"]) if n[1] != instr("melody", "Flute")} == {"pad"}


# acid techno

ACID = "Mode Collapse, acid techno"
STEP = 15 / 138  # s
OF_MACHINE = {which: what for what, (which, *_) in KITS["Electronic"].items() if what != "ohat"}  # (an open hat is a long one)
who_plays = {(i, part): signs for i, mix in enumerate(acid.MIXES.values()) for part, signs in mix.items()}


def machines(bars, seed=1, **change):
    """What the band sends in so many bars of the tune, and the introduction: the conductor, and [(which sixteenth from the tune's first, part or
    drum, sixteenths long, MIDI number, its Turn, its desk, how loud)]."""
    s, clock = merge(MOODS[ACID], change), Clock()
    c = Conductor(clock, random.Random(seed))
    c.apply(s)
    c.reset()
    run(c, clock, (8 + bars) * 16 * STEP)
    assert c.error is None, c.error
    first, out = min(n[0] for n in clock.notes), []
    for at, which, long, *p in clock.notes:
        told, drum = int(which) in TOLD.values(), OF_MACHINE.get(which)
        part = ("ohat" if drum == "hat" and long > 0.3 else drum) or (("melody", "pulse", "pad", "bass")[int(p[2])] if told else "pad")
        out.append((round((at - first) / STEP - 128, 3), part, abs(long) / STEP, None if drum else round(69 + 12 * math.log2(p[0] / 440)),
                    Turn(*p[3:OWN], long < 0) if told else None, Desk(*p[OWN:]) if len(p) > OWN else None, p[0] if drum else p[1]))
    return c, sorted(out, key=lambda n: n[0])


def test_acid_techno_stands_on_one_note_because_the_tune_can():
    """Each of the waltz's chords begins with a long note that is its root, so over one that stays they can still be told apart. The bass goes where the tune
    has the half step under the home note, and nowhere else."""
    was, t = tunes.TUNES["Mode Collapse"], tunes.ARRANGED[ACID]
    at, home = 0, music.KEYS.index(was.key)
    for root, _, bars in genres.spans(was):
        first = next(n for n in was.melody.melody if n.t == at)
        assert first.dur >= 4 and (first.midi - home - root) % 12 == 0, at
        at += bars * 3
    assert at == was.melody.beats and (t.metre, t.k, t.swing) == (4, 1, 0) and bar_seconds(t.tempo, 4) == pytest.approx(240 / acid.BPM)
    assert [(e["chord"], e["beats"]) for e in t.loop] == [("i", 16)] * 7 + [("V", 16)]
    assert [any((n.midi - home) % 12 == 11 for n in t.melody.between(a, a + 16)) for a in range(0, 128, 16)] == [False] * 7 + [True]


def test_a_waltz_s_run_goes_round_in_sixteenths():
    """Two of its bars to two of these. A long note is two beats longer, what leads on from it stays at the end, and a run in threes is ten threes over four."""
    three, four = tunes.TUNES["Mode Collapse"].melody, tunes.ARRANGED[ACID].melody
    assert (four.bar, four.bars) == (4, 32) and acid.into_four(four) is four
    for i in range(16):
        old, new = three.between(6 * i, 6 * i + 6), four.between(8 * i, 8 * i + 8)
        assert [n.midi % 12 for n in new[:len(old)]] == [n.midi % 12 for n in old] and new[0].t == 8 * i
        if len(old) < 12:
            assert len(new) == len(old) and [n.dur for n in new] == [old[0].dur + 2, *(n.dur for n in old[1:])]
            assert [8 * i + 8 - n.t for n in new[1:]] == [6 * i + 6 - n.t for n in old[1:]]
        else:
            assert [n.t - 8 * i for n in new] == [k / 4 for k in range(30)] and [n.midi for n in new] == 10 * [n.midi for n in new[:3]]
            assert {n.dur for n in new[:-1]} == {0.25} and new[-1].dur == 0.75


@at_all
def test_the_whole_tune_is_there_every_time(seed):
    """In its place to the sixteenth: on the tune's own 303 the first time, the third and the last; the second time on top of the bass's line."""
    band = band_of(ACID, seed)
    for pass_i in range(6):
        lead = {n.t: n.midi for n in band.lines(pass_i)[0]}
        low = {k / 4: midi for k, its in band.rest[pass_i]["bass"].items() for midi, *_ in its if k >= 0}
        for n in band.tune.melody:
            here, midi = (low, n.midi - 12) if band.who(pass_i) == "the bass has it" else (lead, n.midi)
            assert here.get(n.t) == midi, (pass_i, n)


def test_every_eight_bars_one_thing_comes_in_or_goes_out():
    """And what is heard is what the table says (MIXES). From one time through to the next it can be more than one."""
    c, notes = machines(4 * 32 + 1)
    had = None
    for pass_i in range(4):
        for q in range(4):
            a = 512 * pass_i + 128 * q
            here = {n[1] for n in notes if a - 0.1 <= n[0] < a + 7 * 16 - 0.1}  # (the eighth bar may end in a fill)
            table = {part: who_plays[pass_i, part][q] for part in acid.MIXES["the tune"]}
            says = {{"tune": "melody"}.get(part, "snare" if sign == "b" else part) for part, sign in table.items() if sign != "."}
            assert here == says, (pass_i, q)
            assert q == 0 or sum(table[part] != had[part] for part in table) == 1, (pass_i, q)
            had = table
    intro = [{n[1] for n in notes if 64 * i - 128.1 <= n[0] < 64 * i - 80} for i in range(2)]
    assert intro == [{"kick", "bass"}, {"kick", "bass", "hat"}]


@at_all
def test_what_is_held_slides_into_the_next_note(seed):
    """A 303 has one voice. A held note lasts just until the next one of its machine, at another pitch; any other has ended by then."""
    c, notes = machines(4 * 32 + 8, seed)
    for part in ("melody", "bass"):
        its = [n for n in notes if n[1] == part]
        held = [(a, b) for a, b in zip(its, its[1:]) if a[4].held]
        assert len(held) > 60 and all(a[0] + a[2] == pytest.approx(b[0], abs=0.02) and a[3] != b[3] for a, b in held)
        assert all(a[0] + a[2] < b[0] + 0.01 for a, b in zip(its, its[1:]))
        assert all(0 < x <= 1.15 for n in its for x in n[4][:2]) and all(0 <= n[4].accent <= 1.75 for n in its)


def test_a_hand_is_on_the_filters_all_the_way():
    """The bass's opens for two times through. Without the drum the tune's does, from its first note to the last, and never goes back."""
    c, notes = machines(4 * 32)
    bass = [[n[4].opens for n in notes if n[1] == "bass" and 128 * q <= n[0] < 128 * q + 128] for q in range(-1, 8)]
    assert all(max(a) <= min(b) + 0.01 for a, b in zip(bass, bass[1:])) and bass[0][0] < 0.03 and bass[-1][-1] > 0.85
    alone = [x for n in notes if n[1] == "melody" and 1024 <= n[0] < 1536 for x in n[4][:2]]
    assert alone[0] < 0.06 and alone[-1] > 0.8 and all(b > a - 0.16 for a, b in zip(alone, alone[1:]))
    long = [n[4] for n in notes if n[1] == "melody" and n[0] < 512 and n[2] > 16]
    assert len(long) == 11 and all(t.to - t.opens > 0.25 for t in long)  # and in the first time through, each long note is a sweep by itself


def test_accents_that_come_close_together_go_further():
    assert acid.charged([(0, 1.0), (0.25, 0.0), (0.5, 1.0), (0.75, 1.0), (8, 1.0)]) == [
        1.0, 0.0, pytest.approx(1.11, abs=0.01), pytest.approx(1.27, abs=0.01), pytest.approx(1.0, abs=0.001)]


@at_all
def test_the_bass_makes_room_for_the_runs(seed):
    """The first time through: on the home note, between the beats. Under a long note it has its line, and the kick is on every beat."""
    c, notes = machines(32, seed)
    runs = [(4 * a, 4 * b) for a, b in c.band.runs]
    assert len(runs) == 5 and all(b - a == 32 for a, b in runs)
    for a in range(0, 512, 32):
        here = [n for n in notes if n[1] == "bass" and a - 0.1 <= n[0] < a + 31.9]
        if (a, a + 32) in runs:
            assert {round(n[0]) % 4 for n in here} == {2} and len(here) == 8 and len({n[3] for n in here}) == 1
        else:
            assert 18 <= len(here) <= 28 and len({n[3] for n in here}) >= 3
    kick = {round(n[0]) for n in notes if n[1] == "kick"}
    assert {k for k in range(-128, 512, 4) if k % 128 < 112} <= kick


def test_the_last_time_through_the_bass_leaves_the_tune_alone():
    """From the middle on it is softer and softer, so that what is left at the end is the tune."""
    c, notes = machines(4 * 32)
    first, second = ([n[6] for n in notes if n[1] == "bass" and a <= n[0] < a + 256] for a in (1536, 1792))
    assert max(first) - min(first) < 1e-6 and all(b < a + 1e-6 for a, b in zip(second, second[1:])) and second[-1] < 0.75 * first[0]


@at_all
def test_there_is_half_a_bar_of_nothing_before_everyone_comes_back(seed):
    c, notes = machines(3 * 32 + 1, seed)
    end = 3 * 512
    assert not [n for n in notes if end - 8.1 < n[0] < end - 0.1] and not [n for n in notes if n[3] and n[0] < end - 8.1 and n[0] + n[2] > end - 7.3]
    assert {"kick", "hat", "clap", "melody", "bass"} == {n[1] for n in notes if end - 0.1 < n[0] < end + 0.1}


@pytest.mark.parametrize("key", music.KEYS)
def test_acid_techno_in_every_key_keeps_the_two_apart(key):
    """The bass's home note is from G to F sharp and the tune's is two octaves over it."""
    c, notes = machines(4 * 32, key=key)
    home = next(n[3] for n in notes if n[1] == "bass")
    assert acid.LOWEST <= home < acid.LOWEST + 12 and next(n[3] for n in notes if n[1] == "melody") == home + 24
    for part, (lo, hi) in {"melody": (home + 24, 85), "bass": (acid.LOWEST, home + 31), "pad": (45, 69)}.items():
        its = [n[3] for n in notes if n[1] == part]
        assert its and lo <= min(its) and max(its) <= hi, (part, min(its), max(its))


def test_the_listener_says_how_much_of_the_tune_acid_techno_keeps():
    """The page's control "The tune". At the bottom the bass keeps its own upper note, and the struck notes jump up; the runs are there whatever it says."""
    for pull in (1.0, 0.75, 0.0):
        band = band_of(ACID)
        band.pull = pull
        lead, tune = band.lines(3)[0], band.tune.melody
        band.lines(1)
        low = {k / 4: its[0][0] for k, its in band.rest[1]["bass"].items()}
        there = [low.get(n.t) == n.midi - 12 for n in tune]
        up = sum(all(m.midi != n.midi for m in tune if m.t <= n.t < m.end) for n in lead)
        assert all(there) == (pull >= acid.KEEPS) and all(x for x, n in zip(there, tune) if band.runs_at(n.t))
        assert (up == 0) == (pull == 1) and up < 0.6 * len(lead) and all(any(n.t == m.t and n.midi == m.midi for n in lead) for m in tune)


def test_a_303_that_is_told_nothing_is_the_one_that_there_was():
    """Only a band says how it is played. The melody's is a voice that anyone can have; as single notes there is one, the bass's."""
    c, notes = play(MOODS["Techno"], 20)
    assert sum(n[1] == instr("bass", "Acid") for n in notes) > 60 and not [n for n in notes if int(n[1]) in TOLD.values()]
    for name in ("Dawn", "Techno", "Mode Collapse", BOSSA):
        c, notes = play(merge(MOODS[name], {"layers": {"melody": {"voice": "Acid"}}}), 30)
        its = [n for n in notes if n[1] == instr("melody", "Acid")]
        assert its and all(n[2] > 0 and not any(n[6:]) for n in its), name
    assert TOLD["Acid"] == instr("melody", "Acid") not in {v["instrument"] for v in voices.voices().values()}
    assert voices.voices()["Acid"]["instrument"] == instr("bass", "Acid")


def test_the_tools_write_down_how_a_303_has_its_notes(monkeypatch):
    """How long each is, though it may be held, and its turn. Any other is written down as it was sent: -1 s is until the next one."""
    pytest.importorskip("numpy")
    monkeypatch.syspath_prepend(str(ROOT / "tools"))
    import see
    from hear import listed

    held, plain, string = listed({"parts": ["bass", "melody", "melody"], "notes": [
        (0.0, 19.4, -0.1, 55.0, 0.2, 3.5, 0.1, 0.2, 1.0), (0.5, 19.1, 0.1, 220.0, 0.2, 0.5, 0.3, 0.3, 0.0), (1.0, 21, -1, 440.0, 0.1)]})
    assert (held["seconds"], held["turn"], see.step(held["turn"])) == (0.1, [0.1, 0.2, 1.0, True], "!_")
    assert (plain["seconds"], plain["turn"], see.step(plain["turn"])) == (0.1, [0.3, 0.3, 0.0, False], "")
    assert string["seconds"] == -1 and "turn" not in string


def test_acid_techno_on_other_voices():
    """The band's lines go to whatever has the part."""
    for layers in ({"bass": {"voice": "Moog"}, "melody": {"voice": "Flute"}}, {"bass": {"voice": "Upright"}, "melody": {"voice": "Dobro"}},
                   {"bass": {"voice": "Off"}, "melody": {"voice": "Off"}, "pad": {"voice": "Piano"}}):
        c, notes = play(merge(MOODS[ACID], {"layers": layers}), 40)
        assert len(notes) > 300 and not [n for n in notes if int(n[1]) in TOLD.values()]


def test_acid_techno_without_a_band():
    """Another preset can have it, in three as well: a kick on every beat, the bass's line over whatever the chords are, and the filter goes up."""
    for name, metre in (("Mode Collapse", 3), ("Bluegrass", 4), ("Dawn", 4)):
        s = merge(MOODS[name], {"beat": {"drums": "Acid techno", "bass": "Acid techno", "chords": "Acid techno"}, "layers": {
            "pad": {"voice": "Strings"}, "bass": {"voice": "Acid"}, "drums": {"voice": "Electronic", "level": 0.6}}})
        c, notes = play(s, 40)
        beats = 40 / (bar_seconds(s["shape"]["tempo"], metre) / metre)
        kick, bass = [n for n in notes if n[1] == KITS["Electronic"]["kick"][0]], [n for n in notes if int(n[1]) == TOLD["Acid"]]
        assert len({e["k"] for e in c.events if e["kind"] == "step"}) == 4 * metre and 0.9 * beats < len(kick) < beats + 4
        assert len(bass) > 1.6 * beats and max(n[6] for n in bass) > bass[0][6] + 0.4 and sum(e["kind"] == "stab" for e in c.events) > 6
        # one voice: what is held is taken over by the next one (which a swing can have come early), and anything else has ended
        assert all(b[0] > a[0] if a[2] < 0 else b[0] >= a[0] + a[2] - 0.001 for a, b in zip(bass, bass[1:]))
