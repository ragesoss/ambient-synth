"""The tunes: each one's chart, melody and credit (tunes/*.json), and which of them the harmony is playing.

A tune's file has its key and scale, the beats in its bar, its tempo, and one time through it as it is played: its
chart in letter names, a row to a part, bar by bar ("/": the chord goes on), and its melody, a note at a time ([start,
length, MIDI number], in the tune's beats from its first bar; the pickup into that bar is apart), with how it is played
where it is not plainly picked (`breaks.Note`: "slide", "hammer", "double", or "slide-in" and from how far below). A
fiddle tune felt in two (`in_two`) is laid two of its bars to a bar here, at half its tempo: its eighths are the grid's
sixteenths. It has who made it (`credit`), and under what terms it is, if whoever made it has said (`terms`): a tune
with none is played as it was written, and not put in other genres, unless its file says why it can be (`open`).

A tune that somebody has brought (ambient/musicxml.py) is one more, for as long as they keep it (`bring`).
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
    open: str | None = None  # why it can be put in other genres, if that is not in its terms
    genre: str | None = None  # the one that it was put in (ambient/genres.py); none: it is as it was written
    put: int | None = None  # the metre that it was put in (ambient/metres.py); none: its own

    @property
    def of(self) -> str:
        """The name of the tune, whatever genre and whatever metre it is in."""
        name = self.name.removesuffix(f", {self.genre}") if self.genre else self.name
        return name.rpartition(" in ")[0] if self.put else name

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
                d["credit"], d.get("terms"), d.get("terms_url"), d.get("source"), d.get("open"))


TUNES = {t.name: t for t in map(_read, sorted(FOLDER.glob("*.json")))}
ARRANGED: dict[str, Tune] = {}  # the same in other genres (ambient/genres.py puts them here)
PUT: dict[str, Tune] = {}  # and in other metres, as they were written or in a genre: each made when it is first wanted (`named`)
GOES: dict[tuple[str, str], int] = {}  # (tune, genre) -> the metre that its band takes for it (metres.goes)
OWN: dict[str, dict] = {}  # those that somebody has brought (ambient/musicxml.py), as they are kept. They are in TUNES too


def named(name) -> Tune | None:
    """The tune of that name, as it was written, or in another metre ("Red Wing in three"), or in a genre, or both ("Red Wing in three, techno punk"). One that
    somebody has brought is put in a genre when it is first wanted there, and any tune in another metre."""
    if name not in TUNES and name not in ARRANGED and name not in PUT and isinstance(name, str):
        from . import genres, metres
        its, _, genre = name.rpartition(", ")
        if name in OWN or genre not in genres.GENRES:
            its, genre = name, None
        own, _, word = its.rpartition(" in ")
        metre = next((m for m, w in metres.WORDS.items() if w == word), None)
        if its in TUNES:
            if its in OWN and genre:
                genres.put(genres.GENRES[genre], TUNES[its])
        elif own in TUNES and metres.can(TUNES[own], metre, genre):
            if genre:
                genres.put(genres.GENRES[genre], TUNES[own], metre)
            else:
                PUT[its] = metres.put(TUNES[own], metre)
    return TUNES.get(name) or ARRANGED.get(name) or PUT.get(name)


def in_metre(t: Tune | None, metre: int) -> Tune | None:
    """The same tune in that metre, in the genre that it is in. None: it cannot be."""
    if t is None:
        return None
    from . import genres, metres
    its = TUNES[t.of]
    if t.genre and metre not in genres.GENRES[t.genre].metres:
        return None
    word = "" if metre == metres.goes(its, t.genre) else f" in {metres.WORDS.get(metre)}"
    return named(f"{t.of}{word}" + (f", {t.genre}" if t.genre else ""))


def bring(t: Tune, says: dict) -> None:
    """A tune of somebody's own, among the others."""
    forget(t.name)
    TUNES[t.name] = signed(t)
    OWN[t.name] = {**{f: getattr(t, f) for f in KEPT}, "parts": list(t.melody.parts), "notes": [[n.t, n.dur, n.midi] for n in t.melody.notes], "says": says}


def forget(name: str) -> None:
    if name in OWN:
        from . import variation
        variation.clear()
        del OWN[name], TUNES[name]
        for key in [key for key in GOES if key[0] == name]:
            del GOES[key]
        for made in (ARRANGED, PUT):
            for n in [n for n, t in made.items() if t.of == name]:
                del made[n]


KEPT = ("name", "key", "scale", "metre", "k", "tempo", "swing", "loop", "credit")


def bring_back(kept: dict) -> None:
    """A tune as `bring` kept it. What is not one is an error, of whatever kind."""
    melody = breaks.Tune(music.KEYS.index(kept["key"]), sum(kept["parts"]), kept["metre"], tuple(kept["parts"]), [breaks.Note(*n) for n in kept["notes"]])
    t = Tune(**{f: kept[f] for f in KEPT}, melody=melody, terms=None, terms_url=None, source=None)
    if abs(sum(e["beats"] for e in t.loop) * t.k - melody.beats) > breaks.EPS or not melody.notes or t.name in TUNES:
        raise ValueError(f"{t.name!r} cannot be brought back")
    bring(t, dict(kept["says"]))




def playing(state: dict) -> Tune | None:
    """The tune whose chart the harmony plays, if it is one. A chart that others have too says whose it is (`signed`)."""
    h = state["harmony"]
    if h["style"] != "Loop":
        return None
    if line := state.get("melody", {}).get("line"):
        from . import variation
        return variation.playing(line, h["loop"])
    return on_chart(h)


def on_chart(h: dict) -> Tune | None:
    if h["style"] != "Loop":
        return None
    whose = h["loop"][0].get("tune") if isinstance(h["loop"][0], dict) else None
    those = (*TUNES.values(), *ARRANGED.values()) if whose is None else (named(whose),)
    return next((t for t in those if t and t.metre == h["metre"] and t.loop == h["loop"]), None)


def signed(t: Tune) -> Tune:
    """The tune, with its name on the first chord of its chart: no other tune has that chart then."""
    return replace(t, loop=[{**t.loop[0], "tune": t.name}, *t.loop[1:]])


def by_beat(state: dict, tune: Tune, grain: int = 1) -> tuple[list[tuple[int, ...]], list[frozenset]]:
    """The chord on each of the tune's beats, one time through (pitch classes, root first), and the scale under it. `grain`: so many times in each beat."""
    h, slots, home = state["harmony"], music.slots_of(state["tones"]), music.KEYS.index(state["key"])
    chords, scales = [], []
    for i in range(tune.melody.beats * grain):
        pcs = loop_chord(state["key"], slots, h, at_step(h, round(i * 4 / tune.k / grain))[1])[0]
        chords.append(tuple(pcs))
        scales.append(frozenset((home + x) % 12 for x in chord_scale(slots, [(p - home) % 12 for p in pcs])))
    return chords, scales
