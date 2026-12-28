"""The tunes: each one's chart, melody and credit (tunes/*.json), and which of them the harmony is playing.

A tune's file has its key and scale, the beats in its bar, its tempo, and one time through it as it is played: its
chart in letter names, a row to a part, bar by bar ("/": the chord goes on), and its melody, a note at a time ([start,
length, MIDI number], in the tune's beats from its first bar; the pickup into that bar is apart), with how it is played
where it is not plainly picked (`breaks.Note`: "slide", "hammer", "double", or "slide-in" and from how far below). A
fiddle tune felt in two (`in_two`) is laid two of its bars to a bar here, at half its tempo: its eighths are the grid's
sixteenths. It has who made it (`credit`), and under what terms it is, if whoever made it has said (`terms`): a tune
with none is played as it was written, and not put in other genres.
"""

import json
from dataclasses import dataclass, replace
from pathlib import Path

from . import breaks, music
from .harmony import at_step, chord_scale, loop_chord, parse_chart

FOLDER = Path(__file__).parent.parent / "tunes"


@dataclass(frozen=True)
class Tune:
    name: str
    key: str
    scale: str
    metre: int
    k: int  # the tune's bars to one here: 2 laid in two, else 1
    tempo: float  # the Tempo and Swing settings it is played at
    swing: float
    loop: list  # its chart, as a loop of the harmony's
    melody: breaks.Tune
    credit: str  # who made it
    terms: str | None  # the licence it is under, or why it needs none; none: nobody has said
    terms_url: str | None
    source: str | None  # where it was published
    genre: str | None = None  # the one that it was put in (ambient/genres.py); none: it is as it was written

    @property
    def of(self) -> str:
        """The name of the tune, whatever genre it is in."""
        return self.name.removesuffix(f", {self.genre}") if self.genre else self.name

    def in_key(self, key: str, idiom: breaks.Idiom) -> breaks.Tune:
        """The melody in a key (the nearest way to it) and in an instrument's range."""
        up = (music.KEYS.index(key) - self.melody.key) % 12
        return self.melody.moved(up - 12 if up > 6 else up, idiom)


def _read(path: Path) -> Tune:
    d = json.loads(path.read_text(encoding="utf-8"))
    k, bar, bars = 2 if d["in_two"] else 1, d["metre"], sum(d["parts"])
    loop = parse_chart("\n".join(d["chart"]), d["key"], music.preset_slots(d["scale"]), bar)
    notes = [breaks.Note(*n) for n in d["melody"]]
    if d["pickup"]:  # played at the end of each time through, into the next: what is there gives way to it
        end = bars * bar
        start = end + d["pickup"][0][0]
        notes = [replace(n, dur=min(n.dur, start - n.t)) for n in notes if n.t < start - breaks.EPS]
        notes += [breaks.Note(end + t, *n) for t, *n in d["pickup"]]
    return Tune(d["name"], d["key"], d["scale"], bar, k, (d["bpm"] - 50) / 100, d["swing"],
                [{**e, "beats": e["beats"] / k} for e in loop],
                breaks.Tune(music.KEYS.index(d["key"]), bars, bar, tuple(d["parts"]), notes),
                d["credit"], d.get("terms"), d.get("terms_url"), d.get("source"))


TUNES = {t.name: t for t in map(_read, sorted(FOLDER.glob("*.json")))}
ARRANGED: dict[str, Tune] = {}  # the same in other genres (ambient/genres.py puts them here)


def playing(state: dict) -> Tune | None:
    """The tune whose chart the harmony plays, if it is one."""
    h = state["harmony"]
    if h["style"] != "Loop":
        return None
    return next((t for t in (*TUNES.values(), *ARRANGED.values()) if t.metre == h["metre"] and t.loop == h["loop"]), None)


def by_beat(state: dict, tune: Tune) -> tuple[list[tuple[int, ...]], list[frozenset]]:
    """The chord on each of the tune's beats, one time through (pitch classes, root first), and the scale under it."""
    h, slots, home = state["harmony"], music.slots_of(state["tones"]), music.KEYS.index(state["key"])
    chords, scales = [], []
    for beat in range(tune.melody.beats):
        pcs = loop_chord(state["key"], slots, h, at_step(h, round(beat * 4 / tune.k))[1])[0]
        chords.append(tuple(pcs))
        scales.append(frozenset((home + x) % 12 for x in chord_scale(slots, [(p - home) % 12 for p in pcs])))
    return chords, scales
