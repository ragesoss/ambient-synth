"""Somebody's own tunes in the genres (ambient/genres.py `arranged`): six that nobody would play (shapes.py), for a score can be anything."""

import copy
import json
import random
from dataclasses import replace

import pytest

import shapes
from ambient import breaks, evolve, genres, harmony, link, tunes
from ambient.conductor import Conductor
from ambient.genres import EPS
from ambient.state import MOODS, whole

from playing import Clock, play, run
from turns import a_few

REACH = {"Fiddle": (55, 93), "Acoustic guitar": (40, 85), "Vibes": (53, 89), "Harmonica": (52, 88), "Guitar": (40, 88), "Electric guitar": (40, 88)}  # (the others: breaks.IDIOMS, or ANY)


@pytest.fixture(autouse=True)
def own():
    shapes.bring()
    yield
    shapes.forget()


def in_a_genre(f):
    return pytest.mark.parametrize("genre", genres.GENRES)(a_few("name", shapes.SHAPES, 3)(f))


@in_a_genre
def test_it_plays_in_every_genre_and_every_note_can_be_played(name, genre):
    s = whole(f"{name}, {genre}")
    t = tunes.playing(s)
    assert (t.name, t.genre, t.of) == (f"{name}, {genre}", genre, name)
    c, notes = play(s, 60)
    assert len(notes) > 60 * genres.GENRES[genre].sparse and max(at for at, *_ in notes) > 55
    for pass_i in range(5):
        lines = c.band.lines(pass_i)
        assert any(lines), pass_i
        for part, line in zip(("melody", "pulse", "third"), lines):
            voice = s["layers"][part]["voice"] if part != "third" else c.band.third
            idiom = breaks.IDIOMS.get(voice, breaks.ANY)
            lo, hi = REACH.get(voice, (idiom.lo, idiom.hi))
            for n in line:
                assert n.dur > 0 and 0 < n.vel <= 1.3 and lo <= n.midi <= hi and n.t < c.band.tune.beats, (part, n)
                assert n.t > -EPS or n.t >= -c.band.tune.bar * c.band.intro * c.band.k, (part, n)  # (before the tune, only what leads into it)


@in_a_genre
def test_the_chart_is_as_long_as_the_tune_and_has_room(name, genre):
    t, own = tunes.playing(whole(f"{name}, {genre}")), shapes.SHAPES[name]
    assert sum(e["beats"] for e in t.loop) * t.k == t.melody.beats and len(t.loop) <= harmony.LONGEST
    assert t.melody.bars >= genres.LEAST and t.melody.bars % 2 == 0
    assert tunes.signed(t).loop == t.loop and own.credit in t.credit


@pytest.mark.parametrize("name", shapes.SHAPES)
def test_it_evolves_like_any_other(name):
    s, was = whole(f"{name}, gypsy jazz"), copy.deepcopy(whole(f"{name}, gypsy jazz"))
    now, rng, kept = s, random.Random(2), 0
    for _ in range(25):
        now = evolve.step(now, rng, 0.5, 2)[0] or now
        kept += tunes.playing(now) is tunes.playing(s)
        play(now, 6)
    assert now != s and kept and s == was  # it goes on for a while as this tune, and the tune's own settings are not touched


def test_two_of_them_with_one_chart_are_two_tunes():
    a = shapes.SHAPES["Air"]
    b = tunes.signed(replace(a, name="Another air", loop=[{k: v for k, v in e.items() if k != "tune"} for e in a.loop]))
    tunes.bring(b, {"bars": 8})
    try:
        for g in ("", *genres.GENRES):
            for t in ("Air", "Another air"):
                name = f"{t}, {g}" if g else t
                assert tunes.playing(whole(name)).name == name
    finally:
        tunes.forget("Another air")


def test_when_it_is_taken_away_nothing_is_left_of_it():
    assert whole("Air, dub")
    shapes.forget()
    assert whole("Air") is None and whole("Air, dub") is None and not any(n.startswith("Air") for n in (*tunes.TUNES, *tunes.ARRANGED, *MOODS))


def test_a_note_is_not_shortened_to_nothing():
    assert genres.some(0.5, 1.0) == 0.5 and genres.some(-0.1, 0.4) == 0.2 and genres.some(0.0, 0.1) == 0.05


@pytest.mark.parametrize("name", list(tunes.TUNES))
def test_a_score_plays_the_same_from_the_catalogue_and_after_import_and_reload(name):
    def played(state):
        clock = Clock()
        c = Conductor(clock, random.Random(732))
        c.break_seed = 732
        c.apply(state)
        t = tunes.playing(state)
        intro = c.band.intro * c.metre() if c.band else 0
        run(c, clock, (intro + t.melody.beats / t.k) * c.beat())
        assert c.error is None
        return clock.notes

    source = tunes.TUNES[name]
    other = "A different title"
    copy_of = replace(source, name=other, credit="My copy", terms=None, terms_url=None, open=None, source=None)
    try:
        tunes.bring(copy_of, {})
        kept = json.loads(json.dumps(tunes.OWN[other]))
        tunes.forget(other)
        tunes.bring_back(kept)
        for genre in ("", *genres.GENRES):
            suffix = f", {genre}" if genre else ""
            original, imported = (whole(n + suffix) for n in (name, other))
            a, b = tunes.playing(original), tunes.playing(imported)
            assert a.of == name and b.of == other and b.credit.startswith("My copy")
            assert link.of(imported) is None
            assert a.melody == b.melody
            assert tunes.unsigned(a.loop) == tunes.unsigned(b.loop)
            assert original == {**imported, "harmony": {**imported["harmony"], "loop": a.loop}}
            # Compare the actual instruments, pitches, timing, gestures and levels, including the accompaniment.
            assert played(original) == played(imported), (name, genre)
    finally:
        tunes.forget(other)
