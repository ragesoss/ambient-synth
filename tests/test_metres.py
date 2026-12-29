"""Tunes in other metres (ambient/metres.py), and the synth's own patterns in five and in seven."""

import random

import pytest

from ambient import conductor, genres, metres, music, patterns, tunes
from ambient.breaks import EPS, strong_beats
from ambient.harmony import METRES, parse_chart
from ambient.state import MOODS, merge, whole
from playing import play
from shapes import SHAPES
from turns import a_few

BOTH = [(name, metre) for name, t in tunes.TUNES.items() for metre in metres.WORDS if metre != t.metre]


def put(name, metre):
    return tunes.named(f"{name} in {metres.WORDS[metre]}")


def downbeats(t):
    """The tune's notes that begin a bar: [which bar, the note]."""
    return [(round(n.t / t.melody.bar), n) for n in t.melody.melody if n.t % t.melody.bar < EPS]


def chord_at(t, beat):
    for e in t.loop:
        beat -= e["beats"] * t.k
        if beat < -EPS:
            return e["chord"]


def subsequence(some, line):
    rest = iter(line)
    return all(x in rest for x in some)


@pytest.mark.parametrize("name, metre", BOTH)
def test_the_tune_is_all_there(name, metre):
    """Nothing is made up when it gets shorter, and nothing lost when it gets longer; what begins a bar goes on beginning one, over the same chord."""
    was, t = tunes.TUNES[name], put(name, metre)
    per = len(metres.CYCLES[metre])
    a, b = [n.midi for n in was.melody.melody], [n.midi for n in t.melody.melody]
    if metre < was.metre or per > 1 and was.metre == 4:
        assert subsequence(b, a) and len(b) > 0.7 * len(a)
    else:
        assert subsequence([n.midi for _, n in downbeats(was)], b) and len(b) >= len(a)
    assert t.melody.bars * per == was.melody.bars and sum(t.melody.parts) == t.melody.bars and t.melody.bar == t.metre == metre
    first = {i: n.midi for i, n in downbeats(was)}
    for i, n in downbeats(t):
        if i * per in first and not metres.stretches(was.melody.notes, was.metre)[-1][1] and name != "Mode Collapse":
            assert n.midi == first[i * per], i
    assert {i for i, _ in downbeats(t)} >= {i // per for i in first if i % per == 0}
    for bar in range(t.melody.bars):
        assert chord_at(t, bar * metre) == chord_at(was, bar * per * was.metre), bar


@pytest.mark.parametrize("name, metre", BOTH)
def test_it_can_be_played(name, metre):
    """One note at a time, on the eighths if it was, none shorter than an eighth; its chart is as long as it is, and changes on the beat."""
    was, t = tunes.TUNES[name], put(name, metre)
    line = t.melody.melody
    grid = lambda x: abs(2 * x - round(2 * x)) < EPS
    for n, nxt in zip(line, line[1:]):
        assert n.t < nxt.t and n.end < nxt.t + EPS
    if all(grid(n.t) for n in was.melody.notes):
        assert all(grid(n.t) and n.dur > 0.5 - EPS for n in line)
    at = 0.0
    for e in t.loop:
        assert abs(at - round(at)) < EPS and 0.25 <= e["beats"] <= genres.LONGEST
        at += e["beats"] * t.k
    assert at == pytest.approx(t.melody.beats)
    assert 50 <= 50 + 100 * t.tempo <= 150 and (t.k == 1 or metre == 4)


@a_few("name, metre", BOTH, 8)
def test_bars_with_the_same_rhythm_are_treated_alike(name, metre):
    was, t = tunes.TUNES[name], put(name, metre)
    if any(runs for _, runs in metres.stretches(was.melody.notes, was.metre)) and metre > was.metre:
        return  # what goes round and round goes on over the bar lines
    per, seen = len(metres.CYCLES[metre]), {}
    bars = lambda x, size: [tuple((round(n.t % size, 3), round(min(n.dur, size - n.t % size), 3)) for n in x.melody.melody if b * size - EPS <= n.t < (b + 1) * size - EPS) for b in range(x.melody.bars)]
    changes = lambda x, b, size: tuple(chord_at(x, b * size + i) != chord_at(x, b * size + i - 1) for i in range(1, size))
    old, new = bars(was, was.metre), bars(t, metre)
    for b in range(0, was.melody.bars, per):
        key = tuple((old[b + i], changes(was, b + i, was.metre)) for i in range(per))
        assert seen.setdefault(key, new[b // per]) == new[b // per], b


def test_the_beat_it_leans_on_is_leant_on():
    """The third beat of a bar of four, on the fourth of five."""
    for name in ("Solventless Hop", "Red Wing", "Big Sciota"):
        was, t = tunes.TUNES[name].melody, put(name, 5).melody
        third = [b for b in range(was.bars) if any(abs(n.t - 4 * b - 2) < EPS for n in was.melody)]
        there = [b for b in third if any(abs(n.t - 5 * b - x) < EPS for n in t.melody for x in strong_beats(5)[1:])]
        assert len(there) > 0.8 * len(third) > 0, name


def test_bars_of_seven_eighths():
    """`recast` takes any lengths: here every bar of a reel is an eighth short."""
    was = tunes.TUNES["Cedar Point Reel"].melody
    t, place = metres.recast(was, (3.5, 3.5))
    assert (t.bars, t.bar, t.beats) == (16, 7, 112) and place(4) == 3.5 and place(8) == 7
    line = [n.midi for n in t.melody]
    assert subsequence(line, [n.midi for n in was.melody]) and len(was.melody) - len(line) <= was.bars
    assert all(abs(2 * n.t - round(2 * n.t)) < EPS for n in t.melody)
    with pytest.raises(ValueError):
        metres.recast(was, (4, 4, 4, 3.5))


def test_there_and_back():
    """The control for the beats to the bar, while a tune plays: it is that tune in that metre, at its tempo or as much faster as it was made; and back."""
    s = whole("Red Wing")
    three = merge(s, {"harmony": {"metre": 3}})
    assert tunes.playing(three) is put("Red Wing", 3) and three["shape"]["tempo"] == put("Red Wing", 3).tempo
    assert merge(three, {"harmony": {"metre": 4}}) == s
    slower = merge(merge(s, {"shape": {"tempo": 0.25}}), {"harmony": {"metre": 5}})
    assert tunes.playing(slower) is put("Red Wing", 5) and 50 + 100 * slower["shape"]["tempo"] == pytest.approx(0.75 * (50 + 100 * put("Red Wing", 5).tempo), abs=0.02)
    punk = merge(whole("Red Wing, techno punk"), {"harmony": {"metre": 3}})
    assert tunes.playing(punk).name == "Red Wing in three, techno punk" and tunes.playing(punk).of == "Red Wing"
    for name in ("Dawn", "Red Wing, tango"):  # no tune, and a band that has one metre: the chords keep their bars, as they did
        assert tunes.playing(merge(MOODS[name], {"harmony": {"metre": 3}})) is None


def test_the_composition_library_has_them():
    """By their names, as it has the presets, and who made them."""
    from ambient import compose
    state = compose.preset("Red Wing in five")
    t = compose.tune(state)
    assert (t["name"], t["metre"], t["in_two"], t["bars"]) == ("Red Wing in five", 5, False, 32) and "Kerry Mills" in t["credit"]["text"]
    assert "Kerry Mills" in compose.phrase(state, seed="a")["credit"]["text"]


def test_a_band_that_takes_a_metre_of_its_own(monkeypatch):
    """It says which bars it wants for a tune. Any other metre that it has can be chosen, the tune's own too, and then that is in the name."""
    for made in (tunes.ARRANGED, tunes.PUT, tunes.GOES):
        monkeypatch.setattr(tunes, next(n for n in ("ARRANGED", "PUT", "GOES") if getattr(tunes, n) is made), dict(made))
    monkeypatch.setitem(genres.GENRES, "odd", None)
    arrange = lambda t: tunes.replace(t, name=f"{t.name}, odd", genre="odd")
    genres.add(genres.Genre("odd", "", arrange, genres.Band, (), metres=(3, 4, 5, 7), bars=lambda t, m: (3.5, 3.5) if m in (None, 7) else metres.CYCLES[m]))
    t = tunes.named("Red Wing, odd")
    assert (t.name, t.of, t.metre, t.put, metres.goes(tunes.TUNES["Red Wing"], "odd")) == ("Red Wing, odd", "Red Wing", 7, None, 7) and t in tunes.ARRANGED.values()
    assert {n.t % 7 for n in t.melody.melody} >= {0, 3.5}
    assert tunes.named("Red Wing in seven, odd") is None and tunes.named("Red Wing in four") is None  # each has one name
    four = tunes.named("Red Wing in four, odd")
    assert (four.of, four.metre, four.put) == ("Red Wing", 4, 4) and four.melody.notes == tunes.TUNES["Red Wing"].melody.notes and "Red Wing in four" not in tunes.PUT
    assert tunes.in_metre(t, 4) is four and tunes.in_metre(four, 7) is t and tunes.in_metre(four, 3).name == "Red Wing in three, odd"


def test_names():
    assert tunes.named("Red Wing in four") is None and tunes.named("Red Wing in six") is None and tunes.named("Red Wing in five, tango") is None
    assert tunes.named("Nothing in five") is None and whole("Red Wing in five, techno punk") is None
    t = tunes.named("Mode Collapse in four, techno punk")
    assert (t.of, t.genre, t.put, t.metre) == ("Mode Collapse", "techno punk", 4, 4) and tunes.playing(whole(t.name)) is t
    assert tunes.named("Mode Collapse in four") is tunes.named("Mode Collapse in four")


@a_few("name, metre", BOTH, 6)
def test_a_tune_in_another_metre_is_played(name, metre):
    """By its own players, all of them, in bars of that metre."""
    t = put(name, metre)
    c, notes = play(whole(t.name), 30)
    assert tunes.playing(c.state) is t and c.breaker is not None and c.band is None
    assert len({e["k"] for e in c.events if e["kind"] == "step"}) == 4 * metre and len(notes) > 60


@a_few("shape", list(SHAPES), 4)
def test_a_score_of_one_s_own(shape):
    """Of whatever form."""
    t = SHAPES[shape]
    tunes.bring(t, {})
    try:
        for metre, word in metres.WORDS.items():
            if metre != t.metre:
                its = tunes.named(f"{t.name} in {word}")
                assert its.melody.bar == metre and sum(e["beats"] for e in its.loop) * its.k == pytest.approx(its.melody.beats)
                play(whole(its.name), 12)
        assert tunes.named(f"{t.name} in {metres.WORDS[7 - t.metre]}, techno punk").of == t.name
    finally:
        tunes.forget(t.name)
    assert not [n for n in (*tunes.ARRANGED, *tunes.PUT) if n.startswith(t.name)]


# The synth's own patterns

def test_every_pattern_has_every_metre():
    for table in (patterns.DRUMS, patterns.BASS_LINES, patterns.CHORD_HITS, patterns.PICKED, patterns.ROLLS):
        assert set(table) == set(METRES) and all(set(table[m]) == set(table[4]) for m in METRES)
    assert set(patterns.STABS) == set(patterns.COMPS) == set(patterns.STRUM) == set(patterns.GROUPS) == set(conductor.SWUNG) == set(METRES)
    for m in METRES:
        rows = [r for style in patterns.DRUMS[m].values() for r in style.values()] + patterns.STABS[m] + patterns.COMPS[m] + list(patterns.CHORD_HITS[m].values())
        assert {len(r) for r in rows} == {4 * m} and (m == 4 or {len(r) for r in patterns.ROLLS[m].values()} == {4 * m})
        assert all(k + long <= 4 * m for line in patterns.BASS_LINES[m].values() for k, _, long, _ in line)


@pytest.mark.parametrize("metre", (5, 7))
def test_the_synth_makes_music_in_five_and_seven(metre):
    """Whatever the preset plays: its drums, basses, chords, and its own melodies."""
    rng = random.Random(metre)
    for name in rng.sample([n for n, m in MOODS.items() if tunes.playing(m) is None], 9):
        s = merge(MOODS[name], {"harmony": {"metre": metre}, "shape": {"tempo": 0.9}, "beat": {
            "drums": rng.choice(list(patterns.DRUMS[4])), "bass": rng.choice(["Walking", "Walk-ups", "Acid line", *patterns.BASS_LINES[4]]),
            "chords": rng.choice(["Stabs", "Comp", "Strum", "Travis", "Boom-chick", "Chop"]), "pulse": rng.choice(["Roll", "Arp"])},
            "melody": {"style": rng.choice(["Phrases", "Motif"])}, "layers": {"drums": {"voice": "Acoustic"}, "bass": {"voice": "Upright"}}})
        c, _ = play(s, 40)
        assert len({e["k"] for e in c.events if e["kind"] == "step"}) == 4 * metre, name


@pytest.mark.parametrize("metre", (5, 7))
def test_the_genres_patterns_go_in_five_and_seven_too(metre):
    """Anyone can pick them by hand, with no band there, and they go on to the end of the bar."""
    for part, table in (("chords", conductor.BAND_CHORDS), ("bass", conductor.BAND_BASS), ("drums", conductor.BAND_DRUMS)):
        for name in table:
            s = merge(MOODS["Bluegrass"], {"harmony": {"metre": metre}, "beat": {"drums": "Off", part: name}, "layers": {"drums": {"voice": "Acoustic", "level": 0.5}}})
            c, _ = play(s, 40)
            if part == "drums":
                assert {e["k"] // 4 for e in c.events if e["kind"] == "drum"} >= {0, metre - 1}, name


def test_a_chart_in_five_and_seven():
    slots = music.preset_slots("major")
    for metre, lengths in ((5, [5, 3, 2, 2, 2, 1]), (7, [7, 4, 3, 3, 2, 2])):
        assert [e["beats"] for e in parse_chart("C | F G | C F G |", "C", slots, metre)] == lengths
