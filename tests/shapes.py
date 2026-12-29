"""Tunes that nobody would play, each with something that a genre's band could trip over."""

import random

from ambient import breaks, genres, music, tunes
from ambient.harmony import parse_chart


def tune(name, key, scale, metre, k, bpm, parts, chart, notes) -> tunes.Tune:
    slots = music.preset_slots(scale)
    loop = [{**e, "beats": e["beats"] / k} for e in parse_chart(chart, key, slots, metre)]
    melody = breaks.Tune(music.KEYS.index(key), sum(parts), metre, tuple(parts), [breaks.Note(*n) for n in notes])
    return tunes.signed(tunes.Tune(name, key, scale, metre, k, (bpm - 50) / 100, 0.0, loop, melody, "Made up for the tests", "CC0", None, None))


def line(seed: int, beats: float, lengths, pitches, rests=0.0) -> list[tuple]:
    """A melody by chance: notes of these lengths, from one to the next by step in these pitches, some of them left out."""
    rng, out, t, i = random.Random(seed), [], 0.0, len(pitches) // 2
    while t < beats - 1e-6:
        d = rng.choice(lengths)
        for x in d if isinstance(d, tuple) else (d,):
            x = min(x, beats - t)
            i = max(0, min(len(pitches) - 1, i + rng.choice((-2, -1, -1, 1, 1, 2))))
            if x > 1e-6 and (rng.random() >= rests or not out):
                out.append((round(t, 6), x, pitches[i]))
            t += x
    return out


def scale(name: str, home: int, lo: int, hi: int) -> list[int]:
    return [m for m in range(lo, hi + 1) if (m - home) % 12 in music.preset_slots(name)]


THREE = (1 / 3, 1 / 3, 1 / 3)
SHAPES = {t.name: t for t in (
    tune("Jig", "D", "major", 3, 1, 150, (16, 16), "| D | / | G | A | D | / | G A | D |\n" * 4,
         line(1, 96, (0.5, (0.5, 0.5), 1, (1, 0.5, 0.5)), scale("major", 2, 62, 81))),
    tune("Air", "F", "major", 4, 1, 60, (8,), "| F | / | Bb | F | Dm | Bb | C | F |", line(2, 32, (2, 4, (3, 1), 6), scale("major", 5, 60, 77))),
    tune("A chord to every beat", "Bb", "minor", 3, 1, 110, (8, 8), "| Bbm F Gb | Db Ab Ebm | F / Bbm | Gb Ab F |\n" * 4,
         line(3, 48, (1, 1, 2, 0.5), scale("minor", 10, 58, 75))),
    tune("Crooked", "E", "dorian", 4, 2, 95, (6, 9, 7), "| Em | / | D | Em | A | Em D |\n| G | D | Em | / | A | / | Em | D | Em |\n| Em D | C# | F | Em | Bm | D | Em |",
         line(4, 88, (THREE, 0.5, (0.25, 0.25), 1, 1.5, 3, 5), scale("dorian", 4, 50, 86), rests=0.25)),
    tune("Drone", "G", "minor_pentatonic", 4, 1, 120, (16,), "| Gm |" + " / |" * 15, [(t, 1, m) for t, m in ((1, 67), (9, 70), (17, 67), (30.5, 65), (33, 67), (47, 67))]),
    tune("Reel", "A", "mixolydian", 4, 2, 100, (8, 8, 8, 8), "| A | / | G | / | A | / | G | A |\n" * 4, line(5, 128, (0.5,), scale("mixolydian", 9, 57, 83))),
)}


def bring() -> None:
    """These tunes, as somebody's own."""
    for t in SHAPES.values():
        tunes.bring(t, {"bars": t.melody.bars})


def forget() -> None:
    for name in SHAPES:
        tunes.forget(name)
