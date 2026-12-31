"""The tunes: each one's chart, melody and credit (tunes/*.json), and which of them the harmony is playing.

A tune's file has its key and scale, the beats in its bar, its tempo, and one time through it as it is played: its
chart in letter names, a row to a part, bar by bar ("/": the chord goes on), and its melody, a note at a time ([start,
length, MIDI number], in the tune's beats from its first bar; the pickup into that bar is apart), with how it is played
where it is not plainly picked (`breaks.Note`: "slide", "hammer", "double", or "slide-in" and from how far below). A
fiddle tune felt in two (`in_two`) is laid two of its bars to a bar here, at half its tempo: its eighths are the grid's
sixteenths. It has who made it (`credit`), and under what terms it is, if whoever made it has said (`terms`): a tune
with none is played as it was written, and not put in other genres, unless its file says why it can be (`open`).

Both readers use `score`. The optional `lead` names an instrument for the original setting. A score that somebody
brings (ambient/musicxml.py) is one more tune for as long as they keep it (`bring`).
"""

import json
from dataclasses import dataclass, replace
from pathlib import Path

from . import breaks, music
from .harmony import at_step, chord_scale, fitted, loop_chord, parse_chart

FOLDER = Path(__file__).parent.parent / "tunes"
LEADS = ("Fiddle", "Acoustic guitar", "Dobro", "Banjo", "Harmonica", "Mandolin")
# Only these arrangements were ever saved without their names. New arrangements
# can share an old preset's chord changes without turning it into a tune.
UNSIGNED_GENRES = {"acid techno", "ambient", "bossa nova", "dub", "gypsy jazz",
                   "math rock", "New Orleans jazz", "tango", "techno punk"}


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
    lead: str | None = None  # a named lead instrument for the original setting, if the score specifies one
    jig: bool = False  # two bars of 6/8 laid out as four dotted beats

    @property
    def of(self) -> str:
        """The name of the tune, whatever genre and whatever metre it is in."""
        name = self.name.removesuffix(f", {self.genre}") if self.genre else self.name
        return name.rpartition(" in ")[0] if self.put else name

    def in_key(self, key: str, idiom: breaks.Idiom) -> breaks.Tune:
        """The melody in a key (the nearest way to it) and in an instrument's range."""
        up = (music.KEYS.index(key) - self.melody.key) % 12
        return self.melody.moved(up - 12 if up > 6 else up, idiom)


def score(*, name: str, key: str, scale: str, metre: int, k: int, bpm: float, swing: float, parts, notes: list[breaks.Note],
          chart: list[dict], credit: str, lead: str | None = None, terms=None, terms_url=None, source=None, permission=None, jig=False) -> Tune:
    """One written score from either reader. Times are written beats, negative for a pickup. BPM counts the synth's beats."""
    bars = sum(parts)
    end = bars * metre
    if notes and notes[0].t < 0:
        pickup = [n for n in notes if n.t < 0]
        start = end + pickup[0].t
        notes = [replace(n, dur=min(n.dur, start - n.t)) for n in notes if 0 <= n.t < start - breaks.EPS]
        notes += [replace(n, t=end + n.t) for n in pickup]
    if k == 2 and bars % 2:  # Complete the last two-bar pair before a band gets the tune.
        notes = notes + [replace(n, t=end + n.t) for n in notes]
        chart, parts, bars = chart * 2, parts * 2, bars * 2
    melody = breaks.Tune(music.KEYS.index(key), bars, metre, tuple(parts), notes)
    loop = fitted([{**e, "beats": e["beats"] / k} for e in chart])
    tempo = round(min(1.0, max(0.0, (bpm - 50) / 100)), 3)
    return signed(Tune(name, key, scale, metre, k, tempo, swing, loop, melody, credit, terms, terms_url, source, permission, lead=lead, jig=jig))


def _read(path: Path) -> Tune:
    d = json.loads(path.read_text(encoding="utf-8"))
    chart = parse_chart("\n".join(d["chart"]), d["key"], music.preset_slots(d["scale"]), d["metre"])
    return score(name=d["name"], key=d["key"], scale=d["scale"], metre=d["metre"], k=2 if d["in_two"] else 1,
                 bpm=d["bpm"], swing=d["swing"], parts=d["parts"], notes=[breaks.Note(*n) for n in d["pickup"] + d["melody"]],
                 chart=chart, credit=d["credit"], terms=d.get("terms"), terms_url=d.get("terms_url"),
                 source=d.get("source"), permission=d.get("open"), lead=d.get("lead"), jig=d.get("jig", False))


def signed(t: Tune) -> Tune:
    """The tune, with its name on the first chord of its chart: no other tune has that chart then."""
    return replace(t, loop=[{**t.loop[0], "tune": t.name}, *t.loop[1:]])


def unsigned(loop: list[dict]) -> list[dict]:
    """Only the music, without the identity used for lookup in a state."""
    return [{k: v for k, v in e.items() if k not in ("tune", "double")} for e in loop]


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
        if genre not in genres.GENRES:
            its, genre = name, None
        own, _, word = its.rpartition(" in ")
        metre = next((m for m, w in metres.WORDS.items() if w == word), None)
        if its in TUNES:
            if genre and (its in OWN or TUNES[its].terms or TUNES[its].open):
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
    t = signed(t)
    TUNES[t.name] = t
    notes = [[n.t, n.dur, n.midi] + ([n.how, n.bend] if n.how != "pick" or n.bend else []) for n in t.melody.notes]
    OWN[t.name] = {**{f: getattr(t, f) for f in KEPT}, "lead": t.lead, "jig": t.jig, "parts": list(t.melody.parts), "notes": notes, "says": says}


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
    t = Tune(**{f: kept[f] for f in KEPT}, melody=melody, terms=None, terms_url=None, source=None, lead=kept.get("lead"),
             jig=kept.get("jig", kept["says"].get("metre") == "6/8" and kept["metre"] == 4))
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


def chart_speed(t: Tune | None) -> int | None:
    """Written bars per backing bar, where both readings fit on the grid."""
    from .genres import of
    if (t and (genre := of(t)) and genre.chart_speed and t.melody.bars % 2 == 0
            and all(e["beats"] * t.k <= 64 and (e["beats"] * t.k * 2) % 1 == 0 for e in t.loop)):
        return t.k
    return None


def at_speed(t: Tune, speed: int) -> Tune:
    """Keep the written notes, including edits, in their own beats. Only the
    chord lengths are stored in backing beats. Tag the reading so that cutting
    a chart in half by hand cannot silently double the melody."""
    if speed == t.k:
        return t
    loop = [{**e, "beats": e["beats"] * t.k / speed} for e in t.loop]
    if speed == 2:
        loop[0]["tune"] = t.name
        loop[0]["double"] = True
    else:
        loop[0].pop("double", None)
    return replace(t, k=speed, loop=loop)


def reading(t: Tune, loop: list) -> Tune:
    """Apply a saved chart's timing to the source arrangement."""
    speed = 2 if isinstance(loop[0], dict) and loop[0].get("double") else 1
    if speed != t.k and chart_speed(t):
        return at_speed(t, speed)
    return t


def earlier_charts(t: Tune):
    """Recognise saved states and melody revisions from before all charts carried a name.
    Two older encodings changed only the division of identical chords, never the melody."""
    if not t.genre:
        return
    from .genres import written_once
    chart = unsigned(t.loop)
    original = TUNES.get(t.of)
    if original and original.metre == t.metre and unsigned(original.loop) == chart:
        # Previously the first chord was split to distinguish this arrangement from the original.
        half = {**chart[0], "beats": chart[0]["beats"] / 2}
        yield [half, half, *chart[1:]]
    merged = written_once(chart)
    if len(merged) < len(chart):
        yield [{**merged[0], "tune": t.name}, *merged[1:]]


def on_chart(h: dict) -> Tune | None:
    if h["style"] != "Loop":
        return None
    loop = h["loop"]
    whose = loop[0].get("tune") if isinstance(loop[0], dict) else None
    if whose is not None:
        t = named(whose)
        if t:
            t = reading(t, loop)
        return t if t and t.metre == h["metre"] and (t.loop == loop or loop in earlier_charts(t)) else None
    # Only public tunes ever had unsigned charts. Try an exact match before a former spelling.
    if not isinstance(loop[0], dict):
        return None
    public = [t for t in (*TUNES.values(), *ARRANGED.values())
              if t.of not in OWN and t.metre == h["metre"] and (not t.genre or t.genre in UNSIGNED_GENRES)]
    for t in public:
        if len(t.loop) == len(loop) and unsigned(t.loop) == loop:
            return t
    return next((t for t in public if len(t.loop) + 1 == len(loop) and loop in earlier_charts(t)), None)


def by_beat(state: dict, tune: Tune, grain: int = 1) -> tuple[list[tuple[int, ...]], list[frozenset]]:
    """The chord on each of the tune's beats, one time through (pitch classes, root first), and the scale under it. `grain`: so many times in each beat."""
    h, slots, home = state["harmony"], music.slots_of(state["tones"]), music.KEYS.index(state["key"])
    chords, scales = [], []
    for i in range(tune.melody.beats * grain):
        pcs = loop_chord(state["key"], slots, h, at_step(h, round(i * 4 / tune.k / grain))[1])[0]
        chords.append(tuple(pcs))
        scales.append(frozenset((home + x) % 12 for x in chord_scale(slots, [(p - home) % 12 for p in pcs])))
    return chords, scales
