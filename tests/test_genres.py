"""Tunes in other genres (ambient/genres.py, gypsy.py, tango.py, dub.py, bossa.py, acid.py, technopunk.py, neworleans.py and mathrock.py; genres.md): what has to be so in any of them, and in these."""

import math
import random
import re
import sys
import types
from pathlib import Path

import pytest

from ambient import acid, ambient, bossa, breaks, dub, evolve, genres, gypsy, harmony, mathrock, metres, music, neworleans, samples, tango, technopunk, tunes, voices
from ambient.conductor import BAND_BASS, BAND_CHORDS, BAND_DRUMS, KITS, TRAPS, Conductor, bar_seconds
from ambient.engine import ORC, Engine
from ambient.genres import AMPED, EPS, JOINT, OWN, TOLD, Breath, Desk, Turn
from ambient.sounds import OF_BANDS, OFF, PATTERNS, instr
from ambient.state import MOODS, merge, whole

from playing import Clock, play, run
from turns import a_few, one_of_each

ROOT = Path(__file__).resolve().parent.parent


def preset(t, like):
    """The settings of a preset for a tune in a genre, made of those of another one in it (as ambient/presets.py makes its own)."""
    s = MOODS[like]
    return merge(s, {"key": t.key, "tones": music.default_tones(music.preset_slots(t.scale), "equal"), "shape": {"tempo": t.tempo, "swing": t.swing},
                     "harmony": {**s["harmony"], "loop": t.loop, "metre": t.metre}})


# The page has presets for the tunes that say under what terms they are. The bands take any: here is every tune in every genre
PRESETS = {t.genre: name for name, t in tunes.ARRANGED.items()}
OTHERS = {t.name: (t, preset(t, PRESETS[t.genre])) for genre in genres.GENRES.values() for tune in tunes.TUNES.values()
          if (t := genres.arranged(genre, tune)).name not in tunes.ARRANGED}
every_one = one_of_each("name", [*tunes.ARRANGED, *OTHERS], lambda name: name.rsplit(", ", 1)[1])  # every genre, with a tune (tests/turns.py)


@pytest.fixture(autouse=True)
def there(request, monkeypatch):
    """A test that asks for one of the others by name finds it with those that have a preset, for as long as it lasts."""
    name = request.node.callspec.params.get("name") if hasattr(request.node, "callspec") else None
    if name in OTHERS:
        monkeypatch.setitem(tunes.ARRANGED, name, OTHERS[name][0])
        monkeypatch.setitem(MOODS, name, OTHERS[name][1])


REACH = {"Acoustic guitar": (40, 85), "Fiddle": (55, 93), "Guitar": (40, 88), "Electric guitar": (40, 88)}  # MIDI numbers: a guitar's 21st fret, a fiddler's
# fourth position, and an electric guitar's 24th fret


def own_of(name):
    """The tune that a name says as it was written, or in the bars that the genre wants for it (Genre.bars)."""
    own, genre = name.rsplit(", ", 1)
    return metres.for_band(tunes.TUNES[own], genres.GENRES[genre]) if genres.GENRES[genre].bars else tunes.TUNES[own]


def band_of(name, seed=1):
    c = Conductor(Engine(), random.Random(seed))
    c.apply(MOODS[name])
    return c.band


# any genre

def test_every_tune_is_in_every_genre_if_it_says_under_what_terms_it_is_or_why_it_can_be_without():
    free = [name for name, t in tunes.TUNES.items() if t.terms or t.open]
    assert set(tunes.ARRANGED) == {f"{name}, {genre}" for name in free for genre in genres.GENRES} and set(free) == set(tunes.TUNES)
    assert [name for name in free if not tunes.TUNES[name].terms] == ["Cedar Point Reel"]
    assert all(name == f"{t.of}, {t.genre}" for name, t in tunes.ARRANGED.items()) and all(t.of == name for name, t in tunes.TUNES.items())


@every_one
def test_it_has_a_preset_that_plays_it_and_the_tune_s_own_credit(name):
    t = tunes.ARRANGED[name]
    own = tunes.TUNES[name.rsplit(",", 1)[0]]
    assert tunes.playing(MOODS[name]) is t and genres.of(t) is genres.GENRES[t.genre] and genres.of(own) is None
    assert t.credit.startswith(own.credit) and (t.terms, t.terms_url, t.source) == (own.terms, own.terms_url, own.source)


@every_one
def test_its_chart_is_as_long_as_the_tune_and_says_what_can_be_played(name):
    t, own = tunes.ARRANGED[name], own_of(name)
    bars = own.melody.bars
    # A change of metre can pack a short reel into fewer than the band's minimum number of bars.
    while bars % 2 or (own is not tunes.TUNES[t.of] and bars < genres.LEAST):
        bars *= 2
    assert sum(e["beats"] for e in t.loop) * t.k == t.melody.beats and t.melody.bars == bars
    assert all(harmony.valid_chord(e["chord"]) for e in t.loop)


def followed(band):
    """How many of the tune's notes the lead has the first time, until the band stops. It must have all of them: in order, on their beats or half a beat early."""
    lead = [(n.t, n.midi) for n in band.lines(0)[0]]
    at = 0
    for n in band.tune.melody:
        if band.silent(0, n.t):
            break
        found = next((i for i in range(at, len(lead)) if lead[i][1] == n.midi and -0.5 - EPS <= lead[i][0] - n.t <= EPS), None)
        assert found is not None, (n, lead[at:at + 3])
        at = found + 1
    return at


@every_one
def test_the_whole_tune_is_there_the_first_time(name):
    """As the band has it, and the band has every note of it as it was. (It can have more: a run in three that goes on for four.)"""
    band = band_of(name)
    assert followed(band) > 20 and is_in(own_of(name), band.tune)


def is_in(tune, melody):
    """Whether a melody has a tune's notes in their order, whatever comes between."""
    its = iter([n.midi % 12 for n in melody.melody])
    return all(n.midi % 12 in its for n in tune.melody.melody)


@pytest.mark.parametrize("name", [*tunes.ARRANGED, *OTHERS])  # every tune: how high it goes is its own
@a_few("seed", range(4), 1)
def test_everyone_stays_on_the_instrument_and_in_the_tune(name, seed):
    band, voices = band_of(name, seed), MOODS[name]["layers"]
    for pass_i in range(6):
        assert len(band.lines(pass_i)) == (3 if band.third else 2)
        for line, part, voice in zip(band.lines(pass_i), ("melody", "pulse", "third"), (voices["melody"]["voice"], voices["pulse"]["voice"], band.third)):
            idiom = breaks.IDIOMS.get(voice, breaks.ANY)
            lo, hi = REACH.get(voice, (idiom.lo, idiom.hi))
            assert all(lo <= n.midi <= hi for n in line), (pass_i, part)
            assert all(n.dur > 0 and 0 < n.vel <= 1.3 and 0 <= n.quick <= 1 and n.t < band.tune.beats for n in line)
            assert min((n.t for n in line), default=0) >= (0 if pass_i else -band.intro * band.k * band.tune.bar)
            if part == "melody" and not band.rings:  # one bow, one breath: a note ends where the next begins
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
    models = [instr(part, s["layers"][part]["voice"]) for part in ("bass", "pad") if s["layers"][part]["voice"] != OFF]
    rhythm = [n for n in clock.notes if n[1] in models or n[1] // 100 == samples.BASS // 100
              or n[1] // 100 in (samples.SAID // 100, samples.WIRED // 100) and int(n[4 + 1]) == 2
              or int(n[1]) in TOLD.values() and int(n[4 + 1]) == 3 or n[1] in AMPED.values() and int(n[4 + 1]) == 2]
    assert len(rhythm) > 200 * genres.of(t).sparse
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
    assert len(said) >= (5 if name in OTHERS else 7) and all((pitch == "ET") == (family == "equal") for slot, pitch in said if slot)
    models = [instr(part, s["layers"][part]["voice"]) for part in ("melody", "pad", "bass") if s["layers"][part]["voice"] != OFF]
    pitched = [n for n in notes if n[1] // 100 in (samples.SAID // 100, samples.BASS // 100, samples.WIRED // 100) or int(n[1]) in (*TOLD.values(), *AMPED.values(), *models)]
    offered = {round(music.pitch_cents(slot, p), 1) for slot in range(12) for p in music.offered(slot) if (p == music.ET) == (family == "equal") or not slot}
    home = music.hz(music.KEYS.index(s["key"]))
    assert len(pitched) > 200 * genres.of(tunes.playing(s)).sparse and {round(1200 * math.log2(n[3] / home) % 1200, 1) % 1200 for n in pitched} <= offered


@every_one
def test_its_band_has_its_lines_on_any_scale(name):
    """One with gaps is no obstacle: a search for the scale's next note that ended too soon has silenced a whole time through."""
    for scale in music.SCALES:
        c = Conductor(Engine(), random.Random(1))
        c.apply(merge(MOODS[name], {"scale": scale}))
        assert all(any(c.band.lines(i)) or c.band.rest[i]["bass"] for i in range(6)), scale  # (in one time through the bass can have it alone)


@every_one
def test_its_band_plays_with_the_others_patterns_too(name):
    """Whoever picks another genre's by hand hears something, from the introduction to the second time round."""
    for i in range(3):
        beat = {part: list(those)[i % len(those)] for part, those in (("chords", BAND_CHORDS), ("bass", BAND_BASS), ("drums", BAND_DRUMS))}
        c, notes = play(merge(MOODS[name], {"beat": beat}), 75)
        assert sum(e["kind"] == "stab" for e in c.events) > 20, beat


def test_a_genre_can_leave_the_chart_as_it_is(monkeypatch):
    """Identical charts keep the same attacks. Only the name on the first chord tells them apart."""
    monkeypatch.setattr(genres, "GENRES", dict(genres.GENRES))
    monkeypatch.setattr(tunes, "ARRANGED", dict(tunes.ARRANGED))
    was, charts = tunes.TUNES["Mode Collapse"], []
    for name in ("same", "same again"):
        genres.add(genres.Genre(name, "", lambda t: genres.replace(t, name=f"{t.name}, {name}", genre=name), genres.Band, ()), "Mode Collapse")
        t = tunes.ARRANGED[f"Mode Collapse, {name}"]
        charts.append(t.loop)
        assert tunes.playing({"harmony": {"style": "Loop", "metre": t.metre, "loop": t.loop}}) is t
        assert tunes.by_beat(preset(t, "Mode Collapse"), t) == tunes.by_beat(MOODS["Mode Collapse"], was)
    assert tunes.playing(MOODS["Mode Collapse"]) is was and charts[0] != charts[1]
    assert all(tunes.unsigned(c) == tunes.unsigned(was.loop) for c in charts)


def test_a_chart_has_room_for_so_many_chords():
    """Above 64 entries, repeated chords are joined. The full written chart can hold 256, each of 64 beats at most."""
    def written(*chords):
        so = genres.Genre("so", "", lambda t: genres.replace(t, name="So", loop=[{"chord": c, "beats": n} for c, n in chords]), genres.Band, ())
        return [(e["chord"], e["beats"]) for e in genres.arranged(so, tunes.TUNES["Cedar Point Reel"]).loop]
    assert written(*20 * [(1, 4), (1, 2), (5, 2)]) == 20 * [(1, 4), (1, 2), (5, 2)]
    assert written(*30 * [(1, 4), (1, 2), (5, 2)]) == 30 * [(1, 6), (5, 2)]
    assert written((1, 100), (4, 4)) == [(1, 64), (1, 36), (4, 4)] and written(*70 * [(1, 4)]) == 4 * [(1, 64)] + [(1, 24)]
    assert written(*40 * [(1, 4), (1, 2), (5, 2)]) == 40 * [(1, 6), (5, 2)]
    crowded = written(*140 * [(1, 2), (5, 2)])
    assert len(crowded) <= harmony.LONGEST and sum(n for _, n in crowded) == 560
    long_first = written((1, 96), *127 * [(4, 1), (5, 1)], (1, 1))
    assert len(long_first) == 256 and max(n for _, n in long_first) == 64 and sum(n for _, n in long_first) == 351


@pytest.mark.parametrize("genre", genres.GENRES)
def test_a_tune_with_an_odd_number_of_bars_comes_round_twice(genre):
    """The bands go by two bars, and some have two of the tune's in one of the synth's."""
    was = tunes.TUNES["Solventless Hop"]
    first = genres.replace(was, loop=[{"chord": 1, "beats": 2.0}] * 9, melody=genres.replace(was.melody, bars=9, parts=(9,), notes=was.melody.between(0, 36)))
    t = genres.arranged(genres.GENRES[genre], first)
    half = len(t.melody.melody) // 2
    assert t.melody.bars == 18 and t.melody.parts == (9, 9) and sum(e["beats"] for e in t.loop) * t.k == 72
    assert [(n.t + 36, n.midi) for n in t.melody.melody[:half]] == [(n.t, n.midi) for n in t.melody.melody[half:]]


def test_a_tune_is_divided_where_its_parts_are():
    """In two, or in four: at a part if one begins near enough, and never so that a stretch is much too short."""
    for name, two, four in (("Cedar Point Reel", [0, 16, 32], [0, 8, 16, 24, 32]), ("Mode Collapse", [0, 16, 32], [0, 8, 16, 24, 32]),
                            ("Perplexity Waltz", [0, 24, 56], [0, 16, 24, 40, 56]), ("Solventless Hop", [0, 8, 18], [0, 4, 8, 12, 18])):
        t = tunes.TUNES[name].melody
        assert (genres.divided(t, 2), genres.divided(t, 4)) == (two, four), name
    one = lambda bars, *parts: genres.divided(breaks.Tune(0, bars, 4, parts, []), 4)
    assert one(64, 64) == [0, 16, 32, 48, 64] and one(12, 12) == [0, 4, 6, 8, 12] and one(3, 3) == [0, 1, 2, 2, 3]


def test_a_waltz_s_chords_come_on_a_beat_in_four():
    """One that comes on its third beat comes on the fourth, where the tune has that beat. (Two thirds of a bar are no number of beats in four.)"""
    t = tunes.TUNES["Perplexity Waltz"]
    assert {round(e["beats"] % 3, 3) for e in t.loop} == {0, 1, 2} and {b % 1 for b in genres.bars_of(t)} == {0, 0.25, 0.75}
    for genre in genres.GENRES.values():
        assert all(e["beats"] * a.k % 1 == 0 for a in [genres.arranged(genre, t)] for e in a.loop), genre.name
    assert {b % 1 for b in genres.bars_of(t, halves=True)} == {0, 0.5}  # or on the third, if a beat is short
    every_beat = genres.replace(tunes.TUNES["Red Wing"], loop=[{"chord": 1 + i % 2, "beats": 0.5} for i in range(256)])
    assert genres.bars_of(every_beat, halves=True) == [0.25] * 256  # and never on top of another


def test_only_a_genre_s_band_has_its_patterns():
    assert {p for part in ("drums", "chords", "bass", "pulse") for p in PATTERNS[part] if p in OF_BANDS} == set(OF_BANDS)
    jigs = {t.name for t in tunes.TUNES.values() if t.jig}
    assert all(MOODS[n]["beat"]["chords"] == "Irish strum" for n in jigs)
    assert {n for n, s in MOODS.items() if set(s["beat"].values()) & set(OF_BANDS)} == set(tunes.ARRANGED) | jigs


def made_up(rng):
    """A tune of some form: its metre, its parts, how often its chords change and how it moves are thrown."""
    metre, scale, key = rng.choice((3, 4)), rng.choice(("major", "minor", "dorian")), rng.choice(music.KEYS)
    parts = rng.choice(((8,), (12,), (8, 10), (4, 4), (16, 8, 16, 8, 8), (6, 6), (20,), (8, 8, 8), (8, 8, 8, 8), (24, 24, 24), (9,), (8, 5)))
    k, bars, slots = rng.choice((1, metre - 2)), sum(parts), music.preset_slots(scale)
    changes = ((2 * metre,), (2 * metre,), (metre, metre), (metre, 2, metre - 2))  # in two bars
    chords, changes = rng.choice((((1, 1, 4, 5, 6), changes), ((1, 1, 4, 5, 6), changes), ((1,), changes[:1])))  # or one chord all through
    long = [beats for _ in range(bars // 2) for beats in rng.choice(changes)] + bars % 2 * [metre]
    loop = [{"chord": rng.choice(chords), "beats": beats / k} for beats in long]
    ways = {3: ((3,), (2, 0.5, 0.5), (1, 1, 1), 6 * (0.5,), (0.75, 0.25, 1, 1)), 4: ((4,), (2, 1, 1), 8 * (0.5,), (1.5, 0.5, 1, 0.5, 0.5))}[metre]
    line, notes, at, t = [m for m in range(52, 74) if (m - music.KEYS.index(key)) % 12 in slots], [], 6, 0.0
    for long in [long for _ in range(bars) for long in rng.choice(ways)]:
        at = min(len(line) - 1, max(0, at + rng.choice((-2, -1, 1, 2, 3))))
        notes += [breaks.Note(t, long, line[at])] if rng.random() < 0.95 else []  # or a rest
        t += long
    return tunes.Tune("Made up", key, scale, metre, k, 0.5, 0.0, loop, breaks.Tune(music.KEYS.index(key), bars, metre, parts, notes), "nobody", None, None, None)


@pytest.mark.parametrize("genre", genres.GENRES)
@a_few("seed", range(10), 2)
def test_a_band_takes_a_tune_of_any_form(genre, seed, monkeypatch):
    own = made_up(random.Random(seed))
    t = genres.arranged(genres.GENRES[genre], own)
    monkeypatch.setitem(tunes.ARRANGED, t.name, t)
    s = preset(t, PRESETS[genre])
    c, notes = play(s, 40, seed)
    assert tunes.playing(s) is t and len(notes) > 100 * genres.GENRES[genre].sparse and max(at for at, *_ in notes) > 36  # (it goes on)
    assert followed(c.band) and is_in(own, c.band.tune)
    for pass_i in range(len(c.band.ROUND) + 1):
        for line in c.band.lines(pass_i):
            assert all(n.dur > 0 and n.t < t.melody.beats and 0 < n.vel <= 1.3 for n in line), pass_i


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


def having(genre):
    return a_few("name", [name for name in (*tunes.ARRANGED, *OTHERS) if name.endswith(f", {genre}")], 3)


@having("gypsy jazz")
def test_one_player_has_the_stop_alone(name):
    """Who has the next time through leads into it. But a tune that goes on until its last bar has the stop to itself."""
    band = band_of(name)
    for pass_i in range(6):
        lead, second = ([n for n in line if n.t > band.stop() + 2] for line in band.lines(pass_i))
        assert bool(lead) != bool(second) and bool(lead) == (band.who(pass_i) != "tune" or band.ends_it), pass_i
    assert not (band.ends_it and name == "Mode Collapse, gypsy jazz")


@having("gypsy jazz")
def test_the_second_guitar_answers_whatever_the_tune_has(name):
    """In its long notes and along with what runs; or, if there is neither, at the end of the notes that last three beats or more."""
    for seed in range(3):
        band = band_of(name, seed)
        for pass_i in (0, 3):
            assert len([n for n in band.lines(pass_i)[1] if 0 <= n.t < band.stop()]) > 8, (seed, pass_i)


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


@a_few("key", music.KEYS, 3)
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


def test_a_run_can_begin_inside_a_bar():
    """It has its figure in the bars that it fills. In one that it comes into late, the note before it is a beat longer, as in any bar."""
    m = tunes.TUNES["Perplexity Waltz"].melody
    m = tango.into_four(m)
    bar = lambda i: [(n.t - 4 * i, n.dur) for n in m.between(4 * i, 4 * i + 4)]
    assert all(abs(a.end - b.t) < EPS for a, b in zip(m.melody, m.melody[1:])) and m.melody[-1].end == m.beats
    assert bar(0) == [(0, 3), (3, 0.5), (3.5, 0.5)] and [t for t, _ in bar(1)] == [0, 0.75, 1, 1.5, 2, 2.5, 3, 3.5]


@having("tango")
def test_a_tango_ends_at_home(name):
    """Home, the dominant and home, whatever the tune has in its last bars: in the last one if it has come home by then, else in the one before."""
    band = band_of(name)
    end, home = band.end(), band.tune.key
    assert end == band.tune.beats - (4 if home in (band.chord_at(band.tune.beats - 4)[0], band.chord_at(band.tune.beats - 2)[0]) else 8)
    assert [band.struck(2, end + at)[0] for at in (0, 1, 3)] == [home, (home + 7) % 12, home] and band.feel(2, end) == "chan-chan"
    for line in band.lines(2):
        strokes = [n for n in line if n.t > end - EPS]
        assert {n.t - end for n in strokes} == {0, 1, 3} and all(n.end < end + 4 + EPS for n in strokes)
        assert all(n.midi % 12 in (*band.struck(2, n.t), (home + 9) % 12) for n in strokes)  # (and the sixth in the last one)
        assert all(n.end < end + 0.5 for n in line if n.t < end - EPS)


@having("tango")
def test_the_bandoneon_is_there_whatever_the_tune_has(name):
    """A tune that neither runs nor rests leaves it nothing to answer. Then it holds notes of the chord, or has the tune with the fiddle; and the last time
    it marks the beat. It is silent where the tune begins, and where the fiddle takes it over on its low strings."""
    band, turn = band_of(name), 4 * band_of(name).parts[-1][0]
    for pass_i, most in ((0, 4), (1, (band.tune.bars - turn // 4) // 2 + 1), (2, 2)):
        lead, second = band.lines(pass_i)
        there = {bar for n in second for bar in range(int(n.t // 4), math.ceil(n.end / 4 - EPS))}
        away = "".join(" " if bar in there or band.silent(pass_i, 4 * bar) else "x" for bar in range(band.tune.bars)).split()
        assert max(map(len, away), default=0) <= most, (pass_i, away)
        for t, end, *_ in band.restless if pass_i != 1 else ():
            for n in [n for n in second if t - EPS <= n.t < end - EPS and n.t < band.end() - EPS and (pass_i == 0 or t < turn)]:
                assert n.midi % 12 in band.chord_at(n.t) or any(abs(m.t - n.t) < EPS and (m.midi - n.midi) % 12 == 0 for m in lead), (pass_i, n)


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
    for name in ("Dawn", "Mode Collapse", "Mode Collapse, gypsy jazz", TANGO, DUB, BOSSA, ACID, TECHNO_PUNK, NEW_ORLEANS, MATH_ROCK, "Mode Collapse, Irish traditional"):
        s, rng = MOODS[name], random.Random(3)
        own = genres.of(tunes.playing(s))
        for part, theirs in (("chords", ("La pompe", "Marcato", "Skank", "Bossa nova", "Acid techno", "Techno punk", "New Orleans", "Math rock", "Irish strum")),
                             ("bass", ("Swing two", "Marcato", "Riddim", "Bossa nova", "Acid techno", "Techno punk", "New Orleans", "Math rock")),
                             ("drums", ("Riddim", "Bossa nova", "Acid techno", "Techno punk", "New Orleans", "Math rock"))):
            met = {evolve._move(f"beat.{part}", s, rng, 0.5)[0]["beat"][part] for _ in range(300)} | {s["beat"][part]}
            assert met & set(OF_BANDS) == {p for p in theirs if own and OF_BANDS[p] == own.name}, (name, part)
        for part, voice, *whose in (("pulse", "Harmonica", TANGO), ("melody", "Acid", ACID), ("pulse", "Guitar", TECHNO_PUNK), ("melody", "Trumpet", NEW_ORLEANS),
                                    ("melody", "Clarinet", NEW_ORLEANS), ("pulse", "Clarinet", NEW_ORLEANS), ("bass", "Tuba", NEW_ORLEANS),
                                    ("melody", "Electric guitar", MATH_ROCK), ("pulse", "Electric guitar", MATH_ROCK, DUB), ("pad", "Electric guitar", MATH_ROCK)):
            met = {evolve._layer(part, s, rng, 1.0)[0]["layers"][part].get("voice") for _ in range(300)} | {s["layers"][part]["voice"]}
            assert (voice in met) == (name in whose), (name, part)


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


@a_few("key", music.KEYS, 3)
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


@having("dub")
def test_a_version_has_the_tune_s_own_halves(name):
    """The table of the mixes is for two halves of sixteen bars. Over others each half still ends as it does there."""
    band = band_of(name)
    after = band.pairs - band.half
    assert band.half == genres.divided(band.tune, 2)[1] // 2 and 2 * band.pairs == band.tune.bars
    for who, mix in parts_of.items():
        for part, signs in mix.items():
            its = band.mixes[who][part]
            assert len(its) == band.pairs and its[:band.half].endswith(signs[8 - min(4, band.half):8]) and its.endswith(signs[-min(4, after):]), (who, part)
    assert dub.laid("abcd efgh ijkl mnop", 8, 8) == "abcdefghijklmnop" and dub.laid("abcd efgh ijkl mnop", 12, 5) == "abcdabcdefghimnop"


@having("dub")
def test_the_bass_goes_where_the_chords_go(name):
    """It is on the chord on its strong beats, and has the root where another chord comes in the middle of a riff."""
    band, came = band_of(name), 0
    for pass_i in range(4):
        for k in range(16 * band.pairs):
            sign, chord, strokes = band.mixes[band.who(pass_i)]["bass"][k // 16], band.chord_at(k / 2), band.strokes("bass", pass_i, k / 2)
            if sign in ".!t" or sign == "-" and k % 16 > 7:
                continue
            if k % 16 and chord != band.chord_at(k / 2 - 0.5):
                came += 1
                assert strokes and strokes[0][0] % 12 == chord[0], (pass_i, k)
            assert k % 16 not in (0, 4, 8) or all(midi % 12 in chord for midi, *_ in strokes), (pass_i, k)
    assert came > 50 or name != "Cedar Point Reel, dub"  # (which has chords of half a bar)


@pytest.mark.parametrize("name", ["Perplexity Waltz, dub"])
def test_a_long_note_is_held_in_bars_that_run_too(name):
    """Two bars of this waltz are a long note and a run. In a run every note is short and dry; that one is not."""
    lead, _ = band_of(name).lines(0)
    assert max(n.dur for n in lead if n.t == 0) > 2 > 0.5 > max(n.dur for n in lead if 3 <= n.t < 4)  # (a short one leads into it)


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
    many = OWN + len(Desk()) + len(Breath())
    assert f"const VALUES = {many};" in (ROOT / "web" / "engine.js").read_text(encoding="utf-8")
    relayed = re.search(r"\ninstr 3 .*?schedule (.*?)\n", ORC.read_text(encoding="utf-8"), re.S)[1]
    assert [int(n) for n in re.findall(r"\bp(\d+)", relayed)] == list(range(4, 4 + 3 + many))  # its instrument, when, how long, and those


def test_nobody_else_touches_the_desk():
    """The notes of every preset but a dub's, and those of a genre that came after it, are as long as they were, and the echo is as it was."""
    from ambient import dance
    with_desk = (", dub", ", acid techno", ", techno punk", ", New Orleans jazz", ", math rock", ", ambient", ", techno",
                 *(f", {s.NAME}" for s in dance.STYLES))
    for name in {n for n in MOODS if not n.endswith(with_desk)}:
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
    monkeypatch.setattr(samples, "LOADED", set())
    import see

    assert [see.way([]), see.way([1, 0.2, 0.1, 400]), see.way([1, 0, 1, 0]), see.way([1, 1.6, 1, 2000])] == ["", "", "~", "~*/2k"]
    assert [see.drum(91, 0.5, 0.4, 0.28, 58), see.drum(91, 0.5, 0.4, 0.28, 128.0, 0, 0, 0, 1, 0, 1, 0)] == ["kick", "tom~"]
    for name in ("Red Wing, math rock", "Red Wing in four, math rock"):  # and its bar 1 is the tune's, however long the introduction is
        assert see.bars_of(whole(name), 1, 1, 1)[1][0]["melody"][:3] == ["1 G4:2.0", "3 G4:1.5", "4.5 B4"], name


# bossa nova

BOSSA = "Mode Collapse, bossa nova"
BEAT = 60 / 132  # s
OF_KIT = {which: what for what, (which, *_) in KITS["Acoustic"].items() if what not in ("clap", "ohat")}


def of_recorded(which, p):
    """Which drum a note is a stroke on, if it is one on the recorded kit."""
    if which != samples.KIT + samples.INDEX["kit"]:
        return None
    return "boom" if p[2] == samples.BIG else samples.PARTS["kit"][p[1]]["stroke"][0]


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
        drum = OF_KIT.get(which) or of_recorded(which, p)
        part = drum or ("bass" if low else ("melody", "pulse", "pad", "bass")[int(p[2])])
        out.append(((at - first) / BEAT - 32, part, long / BEAT, None if drum else round(69 + 12 * math.log2(p[0] / 440)), p))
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


@having("bossa nova")
def test_the_vibes_have_nothing_that_another_tune_has_not(name):
    """The patterns for a run are for one in threes. Of any other, what they play is what the tune has there; and there is something in every two bars. A long
    note may come half a beat early, with one of its chord's under it."""
    if name == BOSSA:
        return
    band = band_of(name)
    second, tune = band.lines(1)[1], band.tune.melody
    its = lambda n, m: m.t - 0.5 - EPS <= n.t < m.end - EPS and (m.midi == n.midi or m.dur >= 4 and n.midi % 12 in band.chord_at(max(n.t + 0.5, m.t)))
    assert all(any(its(n, m) for m in tune) for n in second)
    assert all(any(a - 0.5 <= n.t < a + 8 for n in second) for a, notes, _ in band.phrases if notes)
    assert all(any(n.midi == m.midi for n in second if m.t - 0.5 - EPS <= n.t < m.end) for m in tune if m.dur >= 2)


@having("bossa nova")
def test_the_vibes_leave_room_in_any_tune(name):
    """Eight notes in two bars at the most, whatever the tune has there, and where there are many each is damped as the next one comes."""
    band = band_of(name)
    line = [n for n in band.lines(1)[1] if n.vel > 0.55]  # (without what is under them)
    for a, notes, runs in band.phrases:
        its = [n for n in line if a - 0.5 - EPS <= n.t < a + 7.5 - EPS]
        damped = all(x.end <= y.t + 1 + EPS for x, y in zip(its, its[1:]) if x.dur < 8 and x.t > a - EPS)
        assert 0 < len(its) <= 8 and (len(notes) < 5 or runs or damped), a


@having("bossa nova")
def test_no_major_seventh_is_under_a_tune_that_rests_on_the_root(name):
    """They are a half step apart. A major chord has its sixth there. (Under a minor one the line goes through it on purpose.)"""
    band = band_of(name)
    for bar in range(band.tune.bars):
        pcs, a = band.chord_at(4 * bar), 4 * bar
        if (pcs[1] - pcs[0]) % 12 == 4 and (pcs[-1] - pcs[0]) % 12 == 11:
            assert not [n for n in band.tune.melody if n.midi % 12 == pcs[0] and min(n.end, a + 4) - max(n.t, a) > 1 + EPS], bar


@having("bossa nova")
def test_the_flute_ends_alone_with_the_guitar_in_any_tune(name):
    """They stop for a run near the end, or where there is none for two other bars that have enough in them. After it nobody else comes back. (If there are no
    such bars they play on.)"""
    band = band_of(name)
    beats, its = band.tune.beats, lambda a: [n for n in band.tune.melody if a - EPS <= n.t < a + 8 - EPS]
    enough = lambda a: len(its(a)) >= 5 and its(a)[0].t < a + EPS
    if band.stop == beats:
        assert not [a for a in range(0, beats - 8, 8) if a >= 0.75 * beats and enough(a)]
        return
    assert 0.75 * beats <= band.stop < beats and enough(band.stop)
    assert not [n for n in band.lines(2)[1] if n.t > band.stop + EPS]
    assert not [(what, t) for what in ("bass", "brush") for t in range(band.stop + 1, band.tune.beats) if band.plays(what, 2, t)]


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


@a_few("key", music.KEYS, 3)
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
    for seed in range(2):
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


@pytest.mark.parametrize("name", [n for n, t in tunes.ARRANGED.items() if t.genre not in ("dub", "acid techno", "ambient")])  # (acid techno has no chords for two minutes, and in ambient they are to swell)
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


def machines(bars, seed=1, name=ACID, **change):
    """What the band sends in so many bars of the tune, and the introduction: the conductor, and [(which sixteenth from the tune's first, part or
    drum, sixteenths long, MIDI number, its Turn, its desk, how loud)]."""
    s, clock = merge(MOODS[name], change), Clock()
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


@having("acid techno")
def test_every_note_of_any_tune_is_there_every_time(name):
    """But in the half bar in which nobody plays. On the bass it is as low as that can be."""
    band = band_of(name)
    for pass_i in range(4):
        lead = {n.t: n.midi for n in band.lines(pass_i)[0]}
        low = {k / 4: midi for k, its in band.rest[pass_i]["bass"].items() for midi, *_ in its if k >= 0}
        for n in band.tune.melody:
            if not band.silent(pass_i, n.t):
                here, midi = (low, n.midi - 12) if band.who(pass_i) == "the bass has it" else (lead, n.midi)
                assert here.get(n.t) == midi, (pass_i, n)


@having("acid techno")
def test_the_table_is_for_the_quarters_that_a_tune_has(name):
    """Eight bars each, where a tune has 32. Whatever comes in or goes out does so where a part of it begins."""
    c, notes = machines(4 * tunes.ARRANGED[name].melody.bars + 1, name=name)
    band, bars = c.band, c.band.tune.bars
    assert band.quarters == genres.divided(band.tune, 4)
    for pass_i, (who, mix) in enumerate(acid.MIXES.items()):
        for q, (a, b) in enumerate(zip(band.quarters, band.quarters[1:])):
            fills = {bar for bar in range(a, b) if band.line(bar)[1] == bar + 1}
            here = {n[1] for n in notes if (bar := math.floor(n[0] / 16 + 0.01) - pass_i * bars) in range(a, b) and bar not in fills}
            says = {{"tune": "melody"}.get(part, "snare" if sign == "b" else part) for part, signs in mix.items() if (sign := signs[q]) != "."}
            if mix["tune"][q] == "r":  # only what runs; or every other two bars, where nothing does
                runs = {int(n.t // 4) for n in band.tune.melody if band.runs_at(n.t)} & {*range(a, b)}
                bars_of_it = {int(n.t // 4) for n in band.lines(pass_i)[0]} & {*range(a, b)}
                assert bars_of_it == (runs or {bar for bar in range(a, b) if (bar - a) % 4 > 1 and band.tune.between(4 * bar, 4 * bar + 4)}), (who, q)
                if not bars_of_it - fills:
                    says.discard("melody")
            assert here - {"pad"} == says - {"pad"}, (who, q)  # (the drone goes by its chords)
    lines = sorted({band.line(bar) for bar in range(bars)})
    assert [a for a, _ in lines[1:]] == [b for _, b in lines[:-1]] and all(b - a < 12 for a, b in lines) and set(band.quarters[:4]) <= {a for a, _ in lines}


@having("acid techno")
def test_the_drone_has_every_chord_and_ends_with_the_tune(name):
    """It is there while there is no drum: a note for as long as its chord, four bars at most, and out for the half bar of nothing."""
    bars = tunes.ARRANGED[name].melody.bars
    c, notes = machines(3 * bars + 1, name=name)
    at = 2 * 16 * bars
    low = [(n[0] - at, n[0] - at + n[2], n[3] % 12) for n in notes if n[1] == "pad"][::3]  # three strings to each: the root, the fifth and the root again
    assert low[0][0] == pytest.approx(0, abs=0.05) and all(abs(a[1] - b[0]) < 6 for a, b in zip(low, low[1:]))
    assert low[-1][1] == pytest.approx(16 * bars - 8, abs=0.5) and all(b - a < 70 for a, b, _ in low)
    until = [*(round(b[0]) for b in low[1:]), 16 * bars]
    assert all(pc == c.band.chord_at(beat)[0] for (a, _, pc), b in zip(low, until) for beat in range(round(a / 4), b // 4))


@having("acid techno")
def test_what_is_held_slides_into_the_next_note_of_any_tune(name):
    c, notes = machines(4 * tunes.ARRANGED[name].melody.bars + 4, name=name)
    for part in ("melody", "bass"):
        its = [n for n in notes if n[1] == part]
        held = [(a, b) for a, b in zip(its, its[1:]) if a[4].held]
        assert held and all(a[0] + a[2] == pytest.approx(b[0], abs=0.02) and a[3] != b[3] for a, b in held)
        assert all(a[0] + a[2] < b[0] + 0.01 for a, b in zip(its, its[1:])) and all(n[2] > 0.3 for n in its)
        assert all(0 < x <= 1.15 for n in its for x in n[4][:2]) and all(0 <= n[4].accent <= 1.75 for n in its)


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


@a_few("key", music.KEYS, 3)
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


# techno punk

TECHNO_PUNK = "Mode Collapse, techno punk"
OF_KIT = {which: what for what, (which, *_) in KITS["Acoustic"].items() if what != "clap"}  # (which is its snare)


def gig(times, name=TECHNO_PUNK, seed=1, **change):
    """What the band sends in so many times through and two bars more, from its first note on: the conductor, and [(the tune's beat, part or drum, its
    beats, MIDI number, whether the fifth and the octave are struck with it, the hand on the strings, how loud, its desk)]."""
    s, clock, t = merge(MOODS[name], change), Clock(), tunes.ARRANGED[name]
    c = Conductor(clock, random.Random(seed))
    c.apply(s)
    c.reset()
    beat, before = 60 / technopunk.pace(tunes.TUNES[t.of]), 2 * t.k * t.metre
    run(c, clock, (before + times * t.melody.beats + 2 * t.metre) * beat)
    assert c.error is None, c.error
    first, out = min(n[0] for n in clock.notes), []
    for at, which, long, *p in clock.notes:
        amped = which in AMPED.values()
        what = "tom" if OF_KIT.get(which) == "kick" and p[1] in technopunk.TOMS else OF_KIT.get(which)
        part = what or (("melody", "pulse", "pad")[int(p[2])] if amped else "bass")
        out.append((round((at - first) / beat - before, 2), part, long / beat, None if what else round(69 + 12 * math.log2(p[0] / 440)),
                    amped and p[3] > 0, p[4] if amped else 0, p[0] if what else p[1], Desk(*p[OWN:]) if len(p) > OWN else None))
    return c, sorted(out, key=lambda n: n[0])


@having("techno punk")
def test_techno_punk_is_fast_and_straight_and_has_no_sevenths(name):
    """A tune that is quick already stays as it was, within what a wrist can do; one in three stays in three; and the chords are major or minor."""
    t = tunes.ARRANGED[name]
    own = tunes.TUNES[t.of]
    was = (50 + 100 * own.tempo) * own.k
    now = round(60 * t.metre * t.k / bar_seconds(t.tempo, t.metre), 6)
    assert t.metre == own.metre and t.k == 2 and t.swing == 0 and now == pytest.approx(technopunk.pace(own))
    assert technopunk.PACE[t.metre] <= now <= technopunk.FASTEST and (now > was - 0.001 or was > technopunk.FASTEST)
    slots, was, now = music.preset_slots(t.scale), tunes.by_beat(preset(own, TECHNO_PUNK), own)[0], tunes.by_beat(MOODS[name], t)[0]
    assert {len(harmony.build("C", slots, harmony.chord_of(e), 3, True, random.Random(0))) for e in t.loop} == {3} and min(e["beats"] for e in t.loop) >= 1
    others = {i // t.metre + 1 for i, (a, b) in enumerate(zip(was, now)) if not {*b} <= {*a}}
    # Two changes inside one stroke of the harmony. Keep one of the chords
    # that was there, including the one-beat changes at the ends of the jig's strains.
    crowded = {"Perplexity Waltz": {24, 48}, "Em's Dash": {4, 8, 12, 16}}
    assert len(was) == len(now) and others == crowded.get(t.of, set())
    span = 3 if own.metre == 3 else 2
    for i in range(0, len(was), span):
        assert all(any(set(chord) <= set(source) for source in was[i:i + span]) for chord in now[i:i + span])


def test_a_diminished_chord_has_no_fifth_to_strike():
    own = tunes.TUNES["Red Wing"]
    t = genres.arranged(genres.GENRES["techno punk"], genres.replace(own, loop=[{"chord": c, "beats": 4.0} for c in (1, "iiø", "ii7", "V7")] * (own.melody.beats // 32)))
    assert [e["chord"] for e in t.loop[:4]] == ["I", "ii°", "ii", "V"]
    assert [len(technopunk.power(harmony.build("C", music.preset_slots(t.scale), e["chord"], 3, True, random.Random(0)))) for e in t.loop[:4]] == [3, 2, 3, 3]


@having("techno punk")
def test_the_guitar_strikes_eighths_and_no_third(name):
    """The first time through: a stroke on every eighth, but where the gang shouts. Each is a root, its fifth and its octave, through one amplifier."""
    c, notes = gig(1, name)
    t, band = tunes.ARRANGED[name], c.band
    end = t.melody.beats
    strokes = {n[0]: n for n in notes if n[1] == "pad" and -0.1 < n[0] < end - 0.1}
    bass = {n[0]: n for n in notes if n[1] == "bass" and -0.1 < n[0] < end - 0.1}
    gang = [b for b in range(band.tune.bars) if band.gang(0, b)]
    assert {round(2 * x) for x in strokes} == {round(2 * x) for x in bass}
    assert {b for b in range(band.tune.bars) if sum(t.metre * b - 0.1 < x < t.metre * (b + 1) - 0.1 for x in strokes) < 2 * t.metre} == {*gang}
    assert all(n[3] % 12 == band.chord_at(round(2 * x) / 2)[0] and 40 <= n[3] <= 51 and n[4] for x, n in strokes.items())
    assert all(28 <= n[3] <= 39 for n in bass.values())
    middle = t.metre * band.quarters[2]
    assert {n[5] for x, n in strokes.items() if x < middle - 0.1} == {0, 1} and {n[5] for x, n in strokes.items() if x > middle - 0.1} == {0}


@having("techno punk")
def test_the_whole_tune_is_there_whenever_the_table_says_so(name):
    """As it is, on its beats, in every quarter that has a `t`; and what is struck again or left out is still the tune's."""
    band = band_of(name)
    band.pull = 0.8
    for pass_i in range(4):
        lead = band.lines(pass_i)[0]
        at = {round(n.t, 3): n.midi for n in lead}
        for q, (a, b) in enumerate(zip(band.quarters, band.quarters[1:])):
            its = band.tune.between(band.tune.bar * a, band.tune.bar * b)
            kept = [at.get(round(n.t, 3)) == n.midi for n in its]
            sign = technopunk.MIXES[band.who(pass_i)]["tune"][q]
            assert all(kept) if sign == "t" else sum(kept) > len(kept) / 8, (pass_i, q)
        assert {n.midi for n in lead} <= {n.midi for n in band.tune.melody}


@having("techno punk")
def test_the_band_stops_and_the_tune_goes_on(name):
    """In the break, a stroke to two bars and nothing between; and at the end of the third time two bars with nobody but the sticks."""
    c, notes = gig(3, name)
    t, band = tunes.ARRANGED[name], c.band
    bar, beats = t.metre, t.melody.beats
    others = [n for n in notes if n[1] in ("pad", "bass", "pulse")]
    for pass_i, (a, b) in ((1, (0, bar * band.quarters[1])), (2, (beats - 2 * bar, beats))):
        quiet = [x / 2 for x in range(2 * a, 2 * b) if band.silent(pass_i, x / 2)]
        assert len(quiet) >= (b - a) / 2, pass_i
        for x in quiet:
            assert not [n for n in others if abs(n[0] - pass_i * beats - x) < 0.1], (pass_i, x)
    last = [n for n in notes if 3 * beats - 2 * bar + 1 < n[0] < 3 * beats - 0.1]
    assert {n[1] for n in last} <= {"melody", "rim"} and sum(n[1] == "rim" for n in last) >= bar
    assert {"pad", "bass", "kick"} <= {n[1] for n in notes if abs(n[0] - 3 * beats) < 0.1}  # and everybody is back


def test_there_is_a_count_and_then_two_bars_of_noise():
    for name, slow in ((TECHNO_PUNK, [-12]), ("Cedar Point Reel, techno punk", [-16, -14])):
        c, notes = gig(0, name)
        bar = tunes.ARRANGED[name].metre
        assert [n[0] for n in notes if n[1] == "rim"] == [*slow, *range(-3 * bar, -2 * bar)]
        assert {n[1] for n in notes if n[0] < -2 * bar - 0.1} == {"rim"}
        for part in ("pad", "bass"):
            assert [n[0] for n in notes if n[1] == part and n[0] < -0.1] == [x / 2 for x in range(-4 * bar, 0)]


def test_a_gang_has_the_third_that_the_guitar_leaves_out():
    """In the last bar of a line everybody strikes one rhythm, and the second guitar has whole chords."""
    c, notes = gig(3)
    bars = [(p, b) for p in range(3) for b in range(32) if c.band.gang(p, b)]
    assert len(bars) >= 4
    for p, b in bars:
        here = [n for n in notes if 96 * p + 3 * b - 0.1 < n[0] < 96 * p + 3 * b + 2.9]
        hits = {part: sorted({round(2 * n[0]) for n in here if n[1] == part}) for part in ("pulse", "pad", "bass", "snare", "kick")}
        assert len({tuple(h) for h in hits.values()}) == 1 and 2 <= len(hits["pad"]) <= 4, (p, b)
        assert {n[3] % 12 for n in here if n[1] == "pulse"} == {*c.band.chord_at(3 * b)[:3]}


def test_the_drums_are_half_as_fast_and_twice_as_fast():
    """Snares in two bars of four: the straight beat has four, and the double one eight. The third quarter of the break has two."""
    band, many = band_of("Cedar Point Reel, techno punk"), []
    for pass_i, bar in ((0, 1), (1, 17), (2, 1)):
        band.lines(pass_i)
        many.append(sum(what == "snare" for k in range(8 * bar, 8 * bar + 16) for what, *_ in band.rest[pass_i]["drums"].get(k, [])))
    assert many == [4, 2, 8]


def test_a_waltz_that_runs_in_threes_gallops():
    """Where Mode Collapse's melody goes round in threes, so do the kick and the snare."""
    band = band_of(TECHNO_PUNK)
    band.lines(0)
    kicks = lambda bar: [k - 6 * bar for k in range(6 * bar, 6 * bar + 6) for what, _, hz, *_ in band.rest[0]["drums"].get(k, []) if what == "kick" and not hz]
    assert kicks(2) == [0, 3] and kicks(4) == [0]


def test_the_listener_says_how_much_of_the_tune_techno_punk_keeps():
    """The page's control "The tune". At the top every note of it is there each time; at the bottom the break has a solo of two notes and a wrong one."""
    band = band_of(TECHNO_PUNK)
    band.pull = 1.0
    for pass_i in range(4):
        lead = {(n.t, n.midi) for n in band.lines(pass_i)[0]}
        assert all((n.t, n.midi) in lead for n in band.tune.melody), pass_i
    band = band_of(TECHNO_PUNK)
    band.pull = 0.2
    a, b = (3 * band.quarters[q] for q in (1, 2))
    solo = [n for n in band.lines(1)[0] if a <= n.t < b]
    assert len({n.midi for n in solo[:-1]}) == 2 and solo[-1].midi == max(n.midi for n in solo[:-1]) + 1
    assert all((n.t, n.midi) in {(m.t, m.midi) for m in band.lines(3)[0]} for n in band.tune.melody)  # the first time through is the tune whatever it says


def test_a_note_that_is_struck_again_makes_way_for_the_next_one():
    """In a tune of quick notes on the beat, each with a longer one a third of a beat after it, as jigs have them."""
    own = tunes.TUNES["Red Wing"]
    notes = [breaks.Note(t + a, b, 62 + (t + i) % 9) for t in range(0, own.melody.beats, 2) for i, (a, b) in enumerate(((0, 1 / 3), (1 / 3, 1), (4 / 3, 2 / 3)))]
    t = genres.arranged(genres.GENRES["techno punk"], genres.replace(own, melody=genres.replace(own.melody, notes=notes)))
    band = technopunk.FourPiece(t.melody, tunes.by_beat(MOODS["Red Wing, techno punk"], t)[0], [frozenset(music.preset_slots(t.scale))] * t.melody.beats, 0.0, 1, 2)
    lines = [band.lines(i)[0] for i in range(6)]
    assert len(lines[2]) < len(lines[0]) and all(a.end < b.t + 0.01 for line in lines for a, b in zip(line, line[1:]))


def test_a_guitar_that_is_told_nothing_is_the_one_that_there_was():
    """Only a band says how it is played; as single notes there is one, and any other voice has the chord as three notes."""
    for name in ("Dawn", "Mode Collapse", BOSSA):
        c, notes = play(merge(MOODS[name], {"layers": {"melody": {"voice": "Guitar"}, "pad": {"voice": "Guitar"}}}), 30)
        assert [n for n in notes if n[1] == instr("melody", "Guitar")] and not [n for n in notes if n[1] in AMPED.values()], name
    c, notes = play(merge(MOODS[TECHNO_PUNK], {"layers": {"pad": {"voice": "Piano"}, "melody": {"voice": "Dobro"}, "pulse": {"voice": "Banjo"}}}), 20)
    assert not [n for n in notes if n[1] in AMPED.values()] and len(notes) > 300
    assert AMPED["Guitar"] not in {v["instrument"] for v in voices.voices().values()}


def test_the_tools_write_down_a_chord_as_its_three_notes(monkeypatch):
    pytest.importorskip("numpy")
    monkeypatch.syspath_prepend(str(ROOT / "tools"))
    from hear import listed

    out = listed({"parts": ["pad", "melody"], "notes": [(0.0, 20, 0.1, 110.0, 0.2, 2.18, 165.0, 1.0, 0), (0.5, 20, 0.1, 440.0, 0.2, 0.5, 0, 0, 0)]})
    assert sorted(round(n["midi"]) for n in out if n["part"] == "pad") == [45, 52, 57] and all(n["muted"] == 1 for n in out if n["part"] == "pad")
    assert [n["midi"] for n in out if n["part"] == "melody"] == [69] and "muted" not in next(n for n in out if n["part"] == "melody")


def test_techno_punk_without_a_band():
    """Another preset can have it, in three as well: strokes on every eighth, the bass with them, the snare on 2 and 4 or on 2 and 3."""
    for name, metre in (("Mode Collapse", 3), ("Bluegrass", 4), ("Dawn", 4)):
        s = merge(MOODS[name], {"beat": {"drums": "Techno punk", "bass": "Techno punk", "chords": "Techno punk"}, "shape": {"swing": 0}, "layers": {
            "pad": {"voice": "Guitar"}, "bass": {"voice": "Electric"}, "drums": {"voice": "Acoustic", "level": 0.6}}})
        c, notes = play(s, 30)
        bars = 30 / bar_seconds(s["shape"]["tempo"], metre)
        count = {what: sum(n[1] == KITS["Acoustic"][what][0] for n in notes) for what in ("kick", "snare", "hat")}
        assert len({e["k"] for e in c.events if e["kind"] == "step"}) == 4 * metre and count["snare"] == pytest.approx(2 * bars, abs=5)
        assert count["hat"] == pytest.approx(2 * metre * bars, abs=10) and count["kick"] > 1.4 * bars
        assert sum(n[1] == AMPED["Guitar"] for n in notes) == pytest.approx(2 * metre * bars, abs=9)
        assert sum(n[1] == instr("bass", "Electric") for n in notes) == pytest.approx(2 * metre * bars, abs=9)


# New Orleans jazz

NEW_ORLEANS = "Mode Collapse, New Orleans jazz"
HORNS = ("trumpet", "clarinet", "trombone")


def quarters(name, seed=1, times=4):
    """[(which time, which quarter, its beats, {horn: its sign}, {horn: its notes there})] of a band that varies the tune as a preset has it."""
    band = band_of(name, seed)
    for pass_i in range(times):
        lines = dict(zip(HORNS, band.lines(pass_i)))
        for q, (a, b) in enumerate(zip(band.quarters, band.quarters[1:])):
            yield (band, pass_i, q, (a, b), {who: neworleans.MIXES[band.who(pass_i)][who][q] for who in HORNS},
                   {who: [n for n in line if a - 0.6 <= n.t < b - 0.6] for who, line in lines.items()})


def middle(xs):
    return sorted(xs)[len(xs) // 2]


@having("New Orleans jazz")
def test_it_goes_in_four_and_swings_as_much_as_its_speed_allows(name):
    """A waltz too. At the slowest a beat is parted two to one, and less evenly than straight at the quickest."""
    t = tunes.ARRANGED[name]
    now = 60 * 4 * t.k / bar_seconds(t.tempo, 4)
    assert t.metre == 4 and t.k == 2 and neworleans.SLOWEST - 0.01 <= now <= neworleans.FASTEST + 0.01
    ratio = (1 + t.swing / 3) / (1 - t.swing / 3)
    assert ratio == pytest.approx(2 - 0.25 * (now - neworleans.SLOWEST) / (neworleans.FASTEST - neworleans.SLOWEST))


def test_a_dotted_pair_is_a_swung_one():
    own, m = tunes.TUNES["Perplexity Waltz"].melody, tunes.ARRANGED["Perplexity Waltz, New Orleans jazz"].melody
    assert any(abs(n.dur - 0.75) < 0.01 for n in own.melody) and all(abs(n.t * 2 % 1) < 0.01 for n in m.melody) and [n.t for n in m.notes] == sorted(n.t for n in m.notes)
    for name in ("Mode Collapse", "Solventless Hop"):  # nothing else is touched
        assert neworleans.undotted(tunes.TUNES[name].melody) == tunes.TUNES[name].melody


@having("New Orleans jazz")
def test_its_dominants_have_sevenths_and_nothing_that_is_put_in_rubs_against_the_tune(name):
    t = tunes.ARRANGED[name]
    own = tunes.TUNES[t.of]
    pcs = lambda c: harmony.build("C", music.preset_slots(t.scale), c, 3, False, random.Random(0))
    assert all(e["chord"].endswith("7") for e in t.loop if pcs(e["chord"])[:2] == [7, 11])
    plain = [(harmony.any_chord(root, "min" if low else "maj"), 4 * bars) for root, low, bars in genres.spans(own, halves=True)]
    rubs = []
    for chart in (plain, [(e["chord"], 2 * e["beats"]) for e in t.loop]):
        at = whole = 0.0
        for chord, beats in chart:
            whole += neworleans.rubs(pcs(chord), t.melody.melody, at, at + beats, t.melody.key)
            at += beats
        rubs.append(whole)
        assert at == t.melody.beats
    assert rubs[1] <= rubs[0] + 0.15 * t.melody.beats and len(t.loop) > len(plain) / 2


@having("New Orleans jazz")
def test_three_horns_have_a_register_each(name):
    """Whenever all three play, the clarinet is above the trumpet and the trombone under it, nearly always at every moment."""
    over = under = many = 0
    for band, _, _, _, signs, notes in quarters(name):
        if signs["trumpet"] not in "tkrh" or signs["clarinet"] not in "ow" or signs["trombone"] not in "lgG":
            continue
        pitch = {who: middle([n.midi for n in line]) for who, line in notes.items() if line}
        assert pitch["clarinet"] >= pitch["trumpet"] + 2 and pitch["trombone"] <= pitch["trumpet"] - 4, pitch
        for n in notes["trumpet"]:
            at = lambda who: next((x.midi for x in notes[who] if x.t <= n.t + 0.05 < x.end), None)
            many += 1
            over += at("clarinet") is None or at("clarinet") > n.midi
            under += at("trombone") is None or at("trombone") < n.midi
    assert many > 60 and over > 0.9 * many and under > 0.97 * many


def test_the_clarinet_is_busy_where_the_trumpet_holds_a_note():
    for name in (NEW_ORLEANS, "Perplexity Waltz, New Orleans jazz", "Red Wing, New Orleans jazz"):
        busy, held = [], []
        for band, _, _, (a, b), signs, notes in quarters(name):
            if signs["clarinet"] in "ow" and signs["trumpet"] in "tkrh":
                for t in range(a, b, 4):
                    here = lambda who: sum(t - 0.1 <= n.t < t + 3.9 for n in notes[who])
                    (busy if here("trumpet") >= 6 else held if here("trumpet") <= 3 else []).append(here("clarinet"))
        assert len(held) > 15 and sum(held) / len(held) > 4 and (len(busy) < 5 or sum(busy) / len(busy) < sum(held) / len(held) - 0.5), name


@having("New Orleans jazz")
def test_the_trombone_slides_into_the_next_chord(name):
    """From two to seven semitones away, for most of a beat, and it arrives with the first beat of a bar on a note of its chord."""
    slides = bars = 0
    for band, _, _, (a, b), signs, notes in quarters(name):
        if signs["trombone"] in "gG":
            bars += (b - a) / 4
            for n in notes["trombone"]:
                if n.breath.slide and n.t % 4 == 3:
                    slides += 1
                    assert 2 <= abs(n.bend) <= 7 and n.t % 1 == 0 and n.midi % 12 in band.chord_at(n.t + 1)[:4] and n.end > n.t + 1.3
    assert slides > bars / 6


@having("New Orleans jazz")
def test_everyone_has_a_place_of_their_own_around_the_beat(name):
    """The trumpet lies back on the beat, and between the beats it is with the drums; the clarinet is a little ahead, and the trombone behind."""
    late = {who: {False: [], True: []} for who in HORNS}
    for *_, notes in quarters(name):
        for who, line in notes.items():
            for n in line:
                if not n.straight:
                    late[who][abs(n.t % 1 - 0.5) < 0.1].append(1000 * n.late)
    mean = {who: {off: sum(x) / len(x) for off, x in its.items() if len(x) > 10} for who, its in late.items()}
    assert 11 < mean["trumpet"][False] < 23 and abs(mean["trumpet"].get(True, 0)) < 6
    assert -12 < mean["clarinet"][False] < -3 and 9 < mean["trombone"][False] < 21


@having("New Orleans jazz")
def test_it_grows_from_the_first_chorus_to_the_last(name):
    """How hard the trumpet blows, and how bright that is; and nobody blows for longer than there is breath."""
    hard = {}
    for band, pass_i, q, _, signs, notes in quarters(name):
        if signs["trumpet"] in "tkrh" and notes["trumpet"]:
            hard[pass_i, q] = sum(n.breath.hard for n in notes["trumpet"]) / len(notes["trumpet"])
    first, last = [v for (p, _), v in hard.items() if p == 0], [v for (p, _), v in hard.items() if p == 3]
    assert min(last) > max(first) + 0.12 and hard[3, 3] == max(hard.values()) or hard[3, 2] == max(hard.values())
    for line in band_of(name).lines(3):
        since = None
        for a, b in zip(line, line[1:]):
            since = a.t if since is None or b.t - a.end > 0.08 and a.t - since > 4 else since
            assert b.t - since < 33, a


def street(times, name=NEW_ORLEANS, seed=1, recorded=False, monkeypatch=None):
    """What the band sends in so many times through and two bars more: the conductor, and [(the tune's beat, instrument, its beats, values)]."""
    if recorded:
        monkeypatch.setattr(samples, "LOADED", set(samples.SAMPLES))
    clock, t = Clock(), tunes.ARRANGED[name]
    c = Conductor(clock, random.Random(seed))
    c.apply(MOODS[name])
    c.reset()
    beat = 60 / neworleans.pace(tunes.TUNES[t.of])
    run(c, clock, (16 + times * t.melody.beats + 8) * beat)
    assert c.error is None, c.error
    first = min(at for at, which, _, *p in clock.notes if which == TRAPS["boom"][0] or of_recorded(which, p) == "boom")  # the big drum begins, and is on the beat
    return c, [((at - first) / beat - 16, which, long / beat, p) for at, which, long, *p in clock.notes]


SOUNDS = {which: what for what, (which, *_) in TRAPS.items() if what != "crash"} | {KITS["Acoustic"][x][0]: x for x in ("snare", "rim")}


@having("New Orleans jazz")
def test_no_two_bars_of_the_drums_are_the_same(name):
    """Not one after the other, and there are press rolls that go on from the second beat or the fourth, and the big four."""
    band = band_of(name)
    rolls = fours = bars = 0
    for pass_i in range(4):
        band.lines(pass_i)
        rest, before = band.rest[pass_i]["drums"], None
        for bar in range(band.tune.bars):
            its = [(x, round(later, 2), what, round(v, 3)) for x in range(8) for later, what, v, *_ in rest.get(8 * bar + x, [])]
            assert not its or its != before, (pass_i, bar)
            before, bars = its, bars + 1
            hits = {(x, what) for x, _, what, _ in its}
            rolls += bool(hits & {(2, "roll"), (6, "roll")})
            fours += any(x == 6 and what == "boom" and v > 0.45 for x, _, what, v in its)
    assert rolls > 0.3 * bars and fours > 0.15 * bars


def test_a_break_belongs_to_one_player(monkeypatch):
    """The last two bars of the first chorus are the clarinet's: a stroke from everybody, and then nobody else but a roll that leads back."""
    c, notes = street(1, recorded=True, monkeypatch=monkeypatch)
    end = tunes.ARRANGED[NEW_ORLEANS].melody.beats
    here = [n for n in notes if end - 7.5 < n[0] < end - 0.3]
    who = {of_recorded(n[1], n[3]) or n[1] for n in here}
    assert samples.BREATH + samples.INDEX["clarinet"] in who and who <= {samples.BREATH + samples.INDEX["clarinet"], "roll"}
    assert len([n for n in here if n[1] == samples.BREATH + samples.INDEX["clarinet"]]) >= 7


def test_stop_time():
    """One stroke to a bar from the banjo, the tuba and the drums, and the tune goes on over it."""
    band = band_of(NEW_ORLEANS)
    lead = band.lines(2)[0]
    a, b = band.quarters[:2]
    for bar in range(a // 4, b // 4 - 1):
        for part in ("banjo", "tuba"):
            struck = [x / 2 for x in range(8) if band.rest[2][part].get(8 * bar + x)]
            assert struck == ([0, 1.5] if bar % 4 == 3 else [0]), (bar, part)
    assert sum(a <= n.t < b and n.t % 4 > 0.4 for n in lead) > 15


@having("New Orleans jazz")
def test_the_drums_have_four_bars_and_then_everybody_comes_back(name):
    band = band_of(name)
    lines = band.lines(3)
    a, b = band.tag
    assert b - a in (8, 16) and band.tune.beats - b in (8, 16)
    assert not [n for n in lines[0] + lines[1] if a - 0.1 < n.t < b - 0.6] and [n for n in lines[2] if a < n.t < b] == [n for n in lines[2] if n.t == b - 1]
    assert not [x for x in range(2 * a, 2 * b) for part in ("banjo", "tuba") if band.rest[3][part].get(x)]
    assert all(any(band.rest[3]["drums"].get(x) for x in range(2 * t, 2 * t + 8)) for t in range(a, b, 4))
    assert [n for n in lines[0] if b - 0.1 < n.t < b + 4]


def test_the_last_word_is_two_strokes():
    """Where the tune's last note is over, a beat's rest, and everybody has two notes, on the second beat and the third."""
    band = band_of(NEW_ORLEANS)
    assert not band.goes_on
    end = band.tune.beats
    for line in band.lines(3):
        assert [n.t for n in line if n.t > end - 4.5] == [end - 3, end - 2]
    for part in ("banjo", "tuba"):
        assert [x / 2 for x in range(2 * end - 9, 2 * end) if band.rest[3][part].get(x)] == [end - 3, end - 2]


def test_a_horn_is_told_how_it_is_blown(monkeypatch):
    """With its recording: fifteen values, the third player's too, and it begins as much sooner as it is slow to speak. Without: the model's."""
    c, notes = street(1, recorded=True, monkeypatch=monkeypatch)
    many = OWN + len(Desk()) + len(Breath())
    for name in (*HORNS, "tuba"):
        its = [n for n in notes if n[1] == samples.BREATH + samples.INDEX[name]]
        assert len(its) > 40 and all(len(n[3]) == many and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in n[3]) for n in its), name
        assert all(0 <= n[3][OWN + 4] <= 1 for n in its)
    lead = [n for n in c.band.lines(0)[0] if n.t >= 0]
    sent = sorted((n for n in notes if n[1] == samples.BREATH + samples.INDEX["trumpet"] and n[0] > -0.2), key=lambda n: n[0])
    beat = 60 / neworleans.pace(tunes.TUNES["Mode Collapse"])
    for n, (at, _, _, p) in zip(lead[:40], sent):
        early = JOINT if n.breath.slur else samples.slow("trumpet", n.midi) * (1 - n.quick)
        swung = 0 if n.straight or n.t % 1 != 0.5 else tunes.ARRANGED[NEW_ORLEANS].swing / 3 / 2
        assert at == pytest.approx(n.t + swung + (n.late - early) / beat, abs=0.01) and round(69 + 12 * math.log2(p[0] / 440)) == n.midi
    monkeypatch.setattr(samples, "LOADED", set())
    c, notes = street(0)
    assert not [n for n in notes if n[1] >= 100] and {instr("melody", "Trumpet"), instr("pulse", "Clarinet"), instr("bass", "Tuba")} <= {n[1] for n in notes}


def test_a_horn_s_notes_are_as_long_as_the_swing_leaves_them(monkeypatch):
    """A slur has no hole and no two notes at once, and the tongue leaves a gap, on the beat and off it."""
    for name in (NEW_ORLEANS, "Perplexity Waltz, New Orleans jazz"):
        c, notes = street(1, name=name, recorded=True, monkeypatch=monkeypatch)
        beat = 60 / neworleans.pace(tunes.TUNES[tunes.ARRANGED[name].of])
        for who in HORNS:
            its = []  # when each is heard, when it begins to end, and whether it is slurred to, s
            for at, which, long, p in notes:
                if which == samples.BREATH + samples.INDEX[who]:
                    early = JOINT if p[OWN + 5] else samples.slow(who, round(69 + 12 * math.log2(p[0] / 440))) * (1 - p[3])
                    its.append((at * beat + early, (at + long) * beat - genres.ON, p[OWN + 5]))
            its.sort()
            over = {way: [end - nxt for (at, end, _), (nxt, _, slur) in zip(its, its[1:]) if nxt - at < 0.7 * beat and bool(slur) == way] for way in (True, False)}
            assert len(over[True]) + len(over[False]) > (5 if who == "trombone" else 20), (name, who)
            assert all(-0.03 < x < 0.03 for x in over[True]) and all(x < 0.002 for x in over[False]), (name, who, {k: (min(v), max(v)) for k, v in over.items() if v})


def test_the_third_player_s_recording_is_asked_for_with_the_others(monkeypatch):
    monkeypatch.setattr(samples, "LOADED", set())
    s = MOODS[NEW_ORLEANS]
    assert set(samples.wanted(s["layers"], genres.besides(s))) == {"trumpet", "clarinet", "trombone", "tuba", "banjo", "kit"}
    for name in MOODS:
        if not name.endswith("New Orleans jazz"):
            assert genres.besides(MOODS[name]) == () and not {"trumpet", "clarinet", "trombone", "tuba"} & set(samples.wanted(MOODS[name]["layers"])), name
    assert genres.besides(merge(s, {"beat": {"pulse": "Off"}})) == ()


def test_new_orleans_without_a_band():
    """Another preset can have it, in three as well: a stroke on every beat, the bass on the first and the third or on the first only, rolls on 2 and 4 or on 2 and 3."""
    for name, metre in (("Mode Collapse", 3), ("Bluegrass", 4), ("Dawn", 4)):
        s = merge(MOODS[name], {"beat": {"drums": "New Orleans", "bass": "New Orleans", "chords": "New Orleans"}, "shape": {"swing": 0}, "layers": {
            "pad": {"voice": "Banjo"}, "bass": {"voice": "Tuba"}, "drums": {"voice": "Acoustic", "level": 0.6}}})
        c, notes = play(s, 30)
        bars = 30 / bar_seconds(s["shape"]["tempo"], metre)
        assert len({e["k"] for e in c.events if e["kind"] == "step"}) == 4 * metre
        assert sum(n[1] == TRAPS["roll"][0] for n in notes) == pytest.approx(2 * bars, abs=4)
        assert sum(n[1] == TRAPS["boom"][0] for n in notes) == pytest.approx(metre * bars, abs=6)
        assert sum(n[1] == instr("bass", "Tuba") for n in notes) == pytest.approx((2 if metre == 4 else 1) * bars, abs=4)
        assert sum(e["kind"] == "stab" for e in c.events) == pytest.approx(metre * bars, abs=6)


def test_the_tools_write_down_how_a_horn_is_blown(monkeypatch):
    pytest.importorskip("numpy")
    monkeypatch.syspath_prepend(str(ROOT / "tools"))
    from hear import listed

    which = samples.BREATH + samples.INDEX["trombone"]
    out = listed({"parts": ["third", "third"], "notes": [(0.0, which, 0.5, 110.0, 0.2, 1.32, 0.4, -5, 20, 0, 0, 0, 0, 0.7, 0, 0.3, 0, 0), (1.0, which, 0.5, 110.0, 0.2, 1.32, 1, 0, 0, 0, 0, 0, 0, 0.7, 1, 0, 0, 0)]})
    assert [n["midi"] for n in out] == [45, 45] and out[0]["breath"] == [0.4, -5, 20, 0.7, 0, 0.3, 0, 0] and "desk" not in out[0]
    assert out[0]["speaks"] == pytest.approx(0.6 * samples.slow("trombone", 45), abs=0.001) and out[1]["speaks"] == JOINT


# math rock

MATH_ROCK = "Red Wing, math rock"
IN_EACH = ["Perplexity Waltz in three, math rock", "Red Wing in four, math rock", "Mode Collapse, math rock", "Red Wing, math rock", "Cedar Point Reel, math rock",
           "Perplexity Waltz in seven, math rock"]  # every way that this band has of counting a bar


def two_guitars(name):
    c = Conductor(Engine(), random.Random(1))
    c.apply(whole(name))
    return c.band


def strikes(band, part, pass_i, a, long, what=None):
    """On which sixteenths of a stretch of the tune a part strikes."""
    return {k - round(4 * a) for k in range(round(4 * a), round(4 * (a + long))) if [x for x in band.strokes(part, pass_i, k / 4) if not what or x[0] == what and not x[2]]}


def test_a_tune_gets_bars_that_it_was_never_counted_in():
    """By itself; and whoever chooses has what they chose. What runs in eighths loses one from every bar, what goes in quarters a beat from every other one."""
    a_waltz, a_reel, a_song = (5,), (3.5, 3.5), (4, 3)
    assert {name: mathrock.bars(t) for name, t in tunes.TUNES.items()} == {
        "Mode Collapse": a_waltz, "Perplexity Waltz": a_waltz, "Red Wing": a_song, "Down Yonder": a_song, "Big Sciota": a_reel, "Cedar Point Reel": a_reel,
        "Chatbot Psychosis": a_reel, "Cognitive Surrender": a_reel, "Em's Dash": a_reel, "Golden Land o' Dreams": a_reel,
        "Lando's Wager": a_reel, "Shitposter's Hornpipe": a_reel, "Solventless Hop": a_reel}
    for t in tunes.TUNES.values():
        assert [sum(mathrock.bars(t, metre)) for metre in (3, 4, 5, 7)] == [3, 4, 5, 7]
        assert mathrock.bars(genres.replace(t, tempo=0.2, k=1)) == ((7,) if t.metre == 4 else (5,))  # a slow one has time for all seven
    assert [[x for x, _ in two_guitars(name).measures[:4]] for name in ("Cedar Point Reel, math rock", MATH_ROCK)] == [[0, 3.5, 7, 10.5], [0, 4, 7, 11]]
    for name, t in tunes.TUNES.items():  # and the page says so when it is 7/8, and not four and three
        assert metres.in_eighths(t) == (["math rock"] if mathrock.bars(t, 7) == (3.5, 3.5) else [])


def test_a_chord_can_begin_between_two_beats():
    """The second bar of 7/8 has its own from its first note on; and a band that says nothing has one to a beat, as before."""
    band, other = two_guitars("Cedar Point Reel, math rock"), band_of(TECHNO_PUNK)
    assert [band.chord_at(x)[0] for x in (0, 3, 3.5, 4)] == [2, 2, 7, 7]
    assert len(band.chords) == 2 * band.tune.beats and len(other.chords) == other.tune.beats


def test_there_is_a_sign_for_every_sixteenth_of_every_bar():
    for kind, beats in mathrock.BEATS.items():
        assert {len(line) for beat in beats.values() for line in beat.values()} == {28 if kind == 7 else round(8 * kind)}, kind
    assert all(len(way) == eighths and set(way) <= set("01234.") for eighths, its in mathrock.FIGURES.items() for way in its)
    assert all(len(fill) < 12 and set(fill) <= set("sgk123") for fill in mathrock.SMALL + mathrock.LARGE)


@pytest.mark.parametrize("name", IN_EACH)
def test_one_guitar_is_where_the_other_is_not(name):
    """While the tune is picked, the second guitar has most of the sixteenths that it leaves, and none that it has. And what is picked over the tune is never a half step from it."""
    band = two_guitars(name)
    end = band.quarters[1]
    tune, other = {round(4 * n.t) for n in band.lines(0)[0] if -EPS < n.t < end - EPS}, strikes(band, "guitar", 0, 0, end)
    assert not tune & other and len(tune | other) > 0.8 * 4 * end
    sounds = lambda t: next(n.midi for n in reversed(band.tune.melody) if n.t < t + EPS)
    for pass_i in range(2):
        for k in range(4 * band.tune.beats):
            if band.sign("guitar", pass_i, k / 4) != "g":
                assert not [n for n in band.strokes("guitar", pass_i, k / 4) if (n.midi - sounds(k / 4)) % 12 in (1, 11)], (pass_i, k)


@having("math rock")
def test_a_tapped_tune_stands_out_from_what_is_hammered_under_it(name):
    band = two_guitars(name)
    for pass_i in range(3):
        for q in [q for q in range(4) if mathrock.MIXES[band.who(pass_i)]["tune"][q] == "t"]:
            a, b = band.quarters[q], band.quarters[q + 1]
            own, its = {(n.t, n.midi) for n in band.tune.between(a, b)}, [n for n in band.lines(pass_i)[0] if a - EPS < n.t < b - EPS]
            assert own <= {(n.t, n.midi) for n in its}
            if tunes.TUNES[tunes.ARRANGED[name].of].jig:
                # Three notes per beat leave no room for a sixteenth
                # under each. Check every slot between aligned taps.
                times = sorted(t for t, _ in own)
                stop = band.measures[-1][0] if band.last(pass_i, len(band.measures) - 1) else b
                slots = {k / 4 for x, y in zip(times, times[1:] + [b])
                         if x < stop - EPS and (4 * x) % 1 == (4 * y) % 1 == 0
                         for k in range(int(4 * x) + 1, int(4 * y))}
                assert slots and {n.t for n in its} - set(times) == slots
            else:
                assert len(its) > 1.8 * len(own)  # eighths have room for one under each
            for n in its:
                tune = n if (n.t, n.midi) in own else tune
                assert n is tune or n.vel < 0.5 * tune.vel, (pass_i, n)


@pytest.mark.parametrize("name", IN_EACH)
def test_a_beat_of_another_length_goes_over_the_tunes_bars(name):
    """The second time through begins with it. It is the same again and again, begins with the tune and hardly ever with a bar of it after that, and is over when the quarter is."""
    band = two_guitars(name)
    end, per = band.quarters[1], round(4 * mathrock.ACROSS[band.tune.bar])
    hats = strikes(band, "drums", 1, 0, end - 3, "ohat")
    assert hats and all((k in hats) == (k % (2 * per) in hats) for k in range(round(4 * end) - 12))
    begin = [round(4 * x) for x, _ in band.measures if x < end - EPS]
    assert sum(k % per == 0 for k in begin) <= len(begin) / 3 and strikes(band, "drums", 1, end, 1, "choke") == {0}


@pytest.mark.parametrize("name", IN_EACH)
def test_everybody_strikes_together_and_then_nobody_does(name):
    """At the end of the first time through and of the third, but one guitar goes on; and in the second everybody has two bars of the tune, note for note, and it has two by itself."""
    band = two_guitars(name)
    (a, _), (b, long) = band.measures[-2:]
    for pass_i in (0, 2):
        kicks = strikes(band, "drums", pass_i, a, b + long - a, "kick")
        assert max(kicks) == round(4 * (b - a)) and len(kicks) > 2
        assert all(strikes(band, part, pass_i, a, b + long - a) == kicks for part in ("guitar", "bass"))
        assert max(n.end for n in band.lines(pass_i)[0]) > b + 2
    for i in band.of(1):
        x, long = band.measures[i]
        its = {round(4 * (n.t - x)) for n in band.tune.between(x, x + long)} if band.together(1, x) else set()
        assert all(strikes(band, part, 1, x, long) == its for part in ("guitar", "bass", "drums")), i


def test_nobody_goes_below_the_lowest_string():
    """A tune that somebody brings can: then the hand hammers over it, and the second guitar goes along above it."""
    band = two_guitars(MATH_ROCK)
    notes = [genres.replace(n, midi=(40, 43, 47, 62, 74, 79, 41, 52)[i % 8]) for i, n in enumerate(band.tune.notes)]
    wide = mathrock.TwoGuitars(genres.replace(band.tune, notes=notes), band.chords, band.scales, band.pull, 1, 1)
    for pass_i in range(3):
        its = [n for line in wide.lines(pass_i) for n in line] + [n for k in range(4 * wide.tune.beats) for n in wide.strokes("guitar", pass_i, k / 4)]
        assert mathrock.LOWEST <= min(n.midi for n in its) and max(n.midi for n in its) <= mathrock.HIGHEST


def test_an_electric_guitar_is_told_how_it_is_struck(monkeypatch):
    """How loud it comes out is one number and how hard it is struck another, recorded or not; and the two guitars are far apart."""
    left, right = mathrock.LEAD.place, mathrock.SECOND.place
    assert right - left > 0.5
    for loaded, which in (({"electric"}, samples.WIRED + samples.INDEX["electric"]), (set(), genres.WIRED["Electric guitar"])):
        monkeypatch.setattr(samples, "LOADED", loaded)
        its = [n for n in play(whole(MATH_ROCK), 20)[1] if n[1] == which]
        assert len(its) > 200 and {(int(n[4 + 1]), round(n[4 + 1] % 1, 2), n[-1]) for n in its} == {(0, left, 0), (2, right, 1)}
        assert all(len(n) == 3 + OWN + len(Desk()) + 5 and 0.3 <= n[-5] <= 1.1 and n[-3] in (mathrock.CLEAN, mathrock.UP) for n in its)


def test_a_recorded_kit_has_other_samples_for_a_softer_stroke(monkeypatch):
    """No two strokes that follow each other are the same one, and a tom is the one that is nearest in pitch. Until the recording is in there is the kit that needs none."""
    its, turns = samples.PARTS["kit"], samples.Counter()
    which = lambda *how: samples.stroke("kit", *how, turns)[1][1]
    assert {x["stroke"][0] for x in its} == set(samples.DRUMS) - {"boom"} and all(set(m) <= set(samples.DRUMS) for m in samples.MIXED.values())
    assert [its[which("snare", v, 0)]["stroke"] for v in (0.2, 0.45, 0.65, 1)] == [["snare", hard] for hard in (0.2, 0.45, 0.65, 0.9)]
    assert [its[which("kick", 0.8, hz)]["stroke"][0] for hz in mathrock.TOMS] == ["high tom", "low tom", "low tom"]
    for part in samples.DRUMS:
        assert part in samples.TOMS or which(part, 0.5, 0) != which(part, 0.5, 0), part
    for loaded in (set(), {"kit"}):
        monkeypatch.setattr(samples, "LOADED", loaded)
        notes = play(whole(MATH_ROCK), 20)[1]
        assert [sum(n[1] == x for n in notes) > 60 for x in (KITS["Acoustic"]["hat"][0], samples.KIT + samples.INDEX["kit"])] == [not loaded, bool(loaded)]


def test_a_recorded_kit_has_rolls_a_woodblock_and_a_big_drum(monkeypatch):
    """A roll is as long as it is asked to be, and as long as it was cut at most; it grows, and nothing else does. The big drum is the kick, read more slowly. In
    another genre the drums are mixed otherwise, and what was played with sticks is not there for brushes."""
    its, turns = samples.PARTS["kit"], samples.Counter()
    for long, comes in ((0.3, 0.3), (0.95, 0.95), (9, 1.6)):
        seconds, (_, i, fast, *_, own) = samples.stroke("kit", "roll", 0.4, 0, turns, "New Orleans", long)
        assert (seconds, its[i]["stroke"], fast, own) == (pytest.approx(comes, abs=0.01), ["roll", 0.35], 1, 3)
    assert all(samples.stroke("kit", part, 0.5, 0, turns)[1][-1] != 3 for part in samples.DRUMS if part not in ("roll", *samples.TOMS))
    (short, kick), (long, big) = (samples.stroke("kit", part, 0.9, 0, turns, "New Orleans") for part in ("kick", "boom"))
    assert its[big[1]]["stroke"] == its[kick[1]]["stroke"] and big[2] == samples.BIG and long == pytest.approx(its[big[1]]["length"] / 48000 / samples.BIG)
    assert samples.stroke("kit", "hat", 0.6, 0, turns, "Riddim")[1][0] < 0.5 * samples.stroke("kit", "hat", 0.6, 0, turns)[1][0]
    assert samples.stroke("kit", "snare", 0.3, 0, turns, "Bossa nova") is None and samples.stroke("kit", "rim", 0.7, 0, turns, "Bossa nova")
    monkeypatch.setattr(samples, "LOADED", {"kit"})
    kit = samples.KIT + samples.INDEX["kit"]
    for name, theirs, models in ((NEW_ORLEANS, {"boom", "snare", "roll", "block"}, set()), (DUB, {"kick", "rim", "hat"}, set()), (BOSSA, {"rim"}, {KITS["Acoustic"]["snare"][0]})):
        notes = play(whole(name), 120)[1]
        assert theirs <= {of_recorded(n[1], n[3:]) for n in notes if n[1] == kit}, name
        assert {n[1] for n in notes} & {i for i, *_ in (*KITS["Acoustic"].values(), *TRAPS.values())} == models, name


def test_a_mandolin_s_chop_is_one_recording_of_a_whole_chord(monkeypatch):
    """Three of them take turns. A minor chord has none: it is struck string by string, and as short. Without the recording, and in the notes that are given to
    another page, there are no keys that no mandolin has."""
    which, root = samples.STRUCK + samples.INDEX["mandolin"], lambda n: round(69 + 12 * math.log2(n[3] / 440))
    monkeypatch.setattr(samples, "LOADED", {"mandolin"})
    s = MOODS["Cedar Point Reel"]
    notes = [n for n in play(s, 40)[1] if n[1] == which]
    chops, strings = [n for n in notes if root(n) < 36], [n for n in notes if root(n) >= 36]
    assert {root(n) % 12 for n in chops} >= {2, 7, 9} and {root(n) // 12 for n in chops} == {0, 1, 2}  # D, G and A
    assert strings and {root(n) % 12 for n in strings} == {11, 2, 6, 4, 7} and all(n[2] <= 0.2 for n in strings)  # B minor and E minor
    assert not {round(n[0], 2) for n in chops} & {round(n[0], 2) for n in strings}
    keys = [part["keys"] for part in samples.PARTS["mandolin"]]
    assert keys[0][0] == 0 and keys[-1][1] == 127 and all(b[0] == a[1] + 1 for a, b in zip(keys, keys[1:]))
    monkeypatch.setattr(samples, "LOADED", set())
    assert not [n for n in play(s, 10)[1] if n[1] < 300 and n[3] < 50 and n[1] == instr("pad", "Mandolin")]


def test_math_rock_without_a_band():
    """Another preset can have it, in any metre: a figure on the strings of the chord, the bass with the kick, and the hats in eighths."""
    for name, metre in (("Mode Collapse", 3), ("Bluegrass", 4), ("Dawn", 5), ("Dawn", 7)):
        s = merge(MOODS[name], {"beat": {"drums": "Math rock", "bass": "Math rock", "chords": "Math rock"}, "shape": {"swing": 0}, "harmony": {"metre": metre} if name == "Dawn" else {},
                                "layers": {"pad": {"voice": "Electric guitar"}, "bass": {"voice": "Electric"}, "drums": {"voice": "Acoustic", "level": 0.6}}})
        c, notes = play(s, 40)
        bars = 40 / bar_seconds(s["shape"]["tempo"], metre)
        count = {what: sum(n[1] == KITS["Acoustic"][what][0] for n in notes) for what in ("kick", "snare", "hat")}
        assert len({e["k"] for e in c.events if e["kind"] == "step"}) == 4 * metre and min(count["kick"], count["snare"]) > 1.5 * bars and count["hat"] > 1.7 * metre * bars
        assert sum(n[1] == genres.WIRED["Electric guitar"] for n in notes) > 1.3 * metre * bars and sum(n[1] == instr("bass", "Electric") for n in notes) > 1.5 * bars


# ambient

IN_ALL = [f"{name}, ambient" for name in ("Cedar Point Reel", "Red Wing", "Down Yonder", "Perplexity Waltz", "Mode Collapse in four", "Cedar Point Reel in five", "Red Wing in seven")]


def duo(name, **melody):
    c = Conductor(Engine(), random.Random(1))
    c.apply(merge(whole(name), {"melody": melody} if melody else {}))
    return c.band


def pc(notes):
    return {n.midi % 12 for n in notes}


@pytest.mark.parametrize("name", IN_ALL)
def test_a_tune_is_as_slow_as_it_can_be_known(name):
    """One note in two and a half seconds is the edge; it has one a second or so, and a chord lasts long enough to float, unless that is the tune's own."""
    t = tunes.playing(whole(name))
    beat, notes = 60 / (50 + 100 * t.tempo), t.melody.notes
    assert ambient.SLOWEST - EPS <= 60 / beat <= ambient.FASTEST + EPS and 0.7 < len(notes) / (t.melody.beats * beat) < 2
    assert min(e["beats"] for e in t.loop) * beat > ambient.SHORTEST and t.melody.beats * beat / len(t.loop) > 5


@pytest.mark.parametrize("name", IN_ALL)
def test_what_is_lit_comes_out_of_the_shade_and_is_the_whole_of_the_second_time(name):
    band = duo(name)
    lead, bones = band.lines(0)[0], band.lines(1)[1]
    lit = [n for n in lead if n.desk == ambient.LIT]
    assert 0.2 < len(lit) / len(lead) < 0.8 and min(n.vel for n in lit) > max([1.7 * n.vel for n in lead if n.desk == ambient.SHADE[0]] + [n.vel for n in lead if n.desk == ambient.HALF[0]])
    assert [(n.t, n.midi % 12) for n in bones] == [(n.t, n.midi % 12) for n in lit] == [(n.t, n.midi % 12) for n in band.light]


@pytest.mark.parametrize("name", IN_ALL)
def test_the_bed_gives_way_to_the_tune_and_never_stops(name):
    """No voice of the chords is a half step from a lit note that begins over it; and one of them is always there, from one time through to the next."""
    band, beats = duo(name), 0
    for pass_i in range(5):
        its = [n for notes in band.strokes("chords", pass_i).values() for n in notes]
        lit = [n for line in band.lines(pass_i) for n in line if n.t >= 0 and n.desk in (ambient.LIT, ambient.AWAY)]
        fades = band.beat * 1e-3
        for n in lit:
            under = [x for x in its if x.t <= n.t < x.end - x.swell[1] / band.beat - fades]
            assert not ambient.rubs(n.midi, pc(under)), (pass_i, n)
        for x in range(band.tune.beats):
            assert any(n.t <= x < n.end for n in its), (pass_i, x)
            beats += 1
    assert beats == 5 * band.tune.beats


@pytest.mark.parametrize("name", IN_ALL)
def test_three_loops_do_not_meet_in_the_same_way_again(name):
    """They are counted from the beginning of the music, so another round has them otherwise; and whatever meets, no two of their notes are a half step apart."""
    band = duo(name)
    first, again = ([[(round(n.t), n.midi) for n in line] for line in band.lines(p)] for p in (2, 6))
    assert first != again and not any(ambient.rubs(x, band.calm()) for x in band.calm())
    for p in (2, 6):
        there = [(n.t, n.midi) for line in band.lines(p) for n in line]
        views = [tuple(sorted((t - a, midi) for t, midi in there if a <= t < a + max(ambient.LOOPS))) for a in range(0, band.tune.beats - max(ambient.LOOPS), band.tune.bar)]
        assert len(set(views)) == len(views) > 10  # from every bar line on, for as long as the longest of them


def test_the_two_players_change_about():
    """Whoever had the tune has its bones in the next round, and what it had is the other one's."""
    band = duo("Cedar Point Reel, ambient")
    many = [[len(line) for line in band.lines(p)] for p in range(8)]
    assert [a > b for a, b in many[:2]] == [True, False] and [a > b for a, b in many[4:6]] == [False, True]


def test_the_listener_says_how_much_of_the_tune_and_of_its_shade_there_is():
    names = lambda pull: {name for p in range(4) for name, *_ in duo("Red Wing, ambient", pull=pull).stages(p)}
    assert names(1.0) == {"tune", "bones"} and names(0.6) == set(ambient.Duo.ROUND) and names(0.1) == {"bones", "apart", "far"}
    shade = lambda x, p: [n.vel for n in duo("Red Wing, ambient", density=x).lines(p)[p // 4] if n.desk != ambient.LIT]
    assert sum(shade(0.0, 0)) < 0.1 * sum(shade(0.5, 0)) < 0.1 * sum(shade(1.0, 0)) and not shade(0.0, 4)


def test_a_long_tune_has_a_round_of_two():
    t = genres.arranged(genres.GENRES["ambient"], genres.replace(genres.twice(tunes.TUNES["Cedar Point Reel"]), name="Long"))
    band = ambient.Duo(t.melody, *tunes.by_beat(preset(t, "Red Wing, ambient"), t, 1), 0.75, 1, 1)
    assert [[name for name, *_ in band.stages(p)] for p in range(3)] == [["tune"], ["bones", "apart", "far"], ["tune"]]


def test_evolve_does_not_make_it_quick():
    """It goes as far as the genre says, also when only one pattern is left of it; with the others as far as it did."""
    for state, lo, hi in ((MOODS["Red Wing, ambient"], 0.05, 0.22), (merge(MOODS["Dawn"], {"beat": {"bass": "Ambient"}}), 0.05, 0.22), (MOODS["Red Wing, tango"], 0.05, 0.95)):
        rng, s, tempi = random.Random(1), merge(state, {"locks": [k for k in evolve.weights() if k != "shape.tempo"]}), []
        for _ in range(200):
            s = evolve.step(s, rng, 0.8)[0]
            tempi.append(s["shape"]["tempo"])
        assert lo <= min(tempi) and max(tempi) <= hi and max(tempi) - min(tempi) > 0.6 * (hi - lo)


def test_a_held_voice_can_come_and_go_slowly():
    """That is told by the note (Play.swell); and a setting that is changed in the middle of a chord does not leave a hole until the next."""
    c, notes = play(MOODS["Red Wing, ambient"], 30)
    bed = [n for n in notes if n[1] in (instr("pad", "Warm"), instr("bass", "Fifths"))]
    assert len(bed) > 8 and all(n[5] > 0.5 and n[6] > 0.5 for n in bed)
    assert all(n[5] + n[6] < n[2] for n in play(merge(MOODS["Red Wing, ambient"], {"shape": {"tempo": 1.0}}), 30)[1] if n[1] in (instr("pad", "Warm"), instr("bass", "Fifths")))  # however fast
    before = len(notes)
    c.apply(merge(c.state, {"layers": {"pad": {"voice": "Glass"}}}))
    run(c, c.engine, 3)
    assert [n for n in notes[before:] if n[1] == instr("pad", "Glass")]


def test_ambient_without_a_band():
    """Another preset can have it, in any metre: each chord is held, and its voices come in one after another."""
    for metre in (3, 4, 5, 7):
        c, notes = play(merge(MOODS["Dawn"], {"beat": {"bass": "Ambient", "chords": "Ambient"}, "harmony": {"metre": metre}, "layers": {"pad": {"voice": "Warm"}, "bass": {"voice": "Fifths"}}}), 60)
        pads, lows = ([n for n in notes if n[1] == instr(*which)] for which in (("pad", "Warm"), ("bass", "Fifths")))
        assert len(pads) >= 6 and len(lows) >= 2 and all(n[5] > 0.1 for n in pads + lows) and len({n[0] for n in pads}) > len(lows)
