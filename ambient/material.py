"""Tunes that others bring (tunes.md): read, checked, and laid out from their first beat to their last.

A tune is plain JSON: its key, and a melody, chords or both. What else it says is taken as it is said, however crooked. What it
does not say is found: how many bars it has, four of them to a phrase, the note that a phrase lands on, which phrase plays another
one again, and chords for a melody that has none (ambient/harmonise.py). It comes in one piece, or in sections and the order that
they are played in, each with other endings if it has any. `read` makes the same of both, one time through it as it is played
(`Brought`); `inspect` says what that is, as a tune that can be brought again.
"""

import copy
import math
import re
from dataclasses import dataclass, field, replace
from itertools import count

from . import asked, breaks, harmonise, harmony, music, tunes
from .asked import OWN, plain, said
from .breaks import EPS, Note
from .form import number
from .state import Invalid, family_of

SAYS = ("name", "credit", "key", "scale", "tuning", "metre", "tempo", "swing", "in_two", "bars", "chords", "notes", "phrases", "parts",
        "sections", "form")
BESIDES = ("beats", "duration", "found", "altered")  # what `tune` (ambient/compose.py), `inspect` and `alter` (ambient/alter.py) say of one, and it need not say
STRETCH = ("bars", "chords", "notes", "phrases")  # what a section has, and an ending
HOWS = ("pick", "slide-in", "slide", "hammer", "pull", "double")
LONGEST = 4096  # beats
FLATS = {"Db": "C#", "D#": "Eb", "Gb": "F#", "G#": "Ab", "A#": "Bb", "Cb": "B", "B#": "C", "E#": "F", "Fb": "E"}
CREDIT = ("text", "terms", "url")


@dataclass
class Laid(breaks.Tune):
    """One time through a tune whose bars are as long as they are, and its phrases and parts where they were said to be."""
    lines: tuple[int, ...] = ()  # the beat on which each bar begins, and the end
    cuts: tuple[tuple[int, int], ...] = ()  # the bars [from, to) of each phrase
    lands: tuple = ()  # the beat on which each phrase's arrival begins, None: it is to be found
    played: tuple = ()  # the earlier phrase that each plays again, or None; OWN: it is to be found
    names: tuple[str, ...] = ()  # its parts'
    lead: list[Note] = field(default_factory=list)  # the pickup into its first bar, before beat 0

    def line(self, b):
        return self.lines[b]

    def phrases(self):
        return list(self.cuts)

    def letters(self):
        return list(self.names)

    def arrival(self, j):
        """Where it was said to be; else the longest note that is heard in the phrase's last bar, until the next one begins (the later
        of two as long). It can have begun before that bar."""
        b0, b1 = self.cuts[j]
        its = self.within(b0, b1)
        if self.lands[j] is not None:
            return next(n for n in its if abs(n.t - self.lands[j]) < EPS)
        until = [min(n.end, then.t) for n, then in zip(its, [*its[1:], Note(self.line(b1), 0, 0)])]
        last = [i for i, t in enumerate(until) if t > self.line(b1 - 1) + EPS] or range(len(its))[-1:]
        return its[max(reversed(last), key=lambda i: until[i] - its[i].t)] if its else None

    def repeats(self, j):
        return super().repeats(j) if self.played[j] is OWN else self.played[j]

    def moved(self, semitones, idiom):
        if not self.notes:
            return replace(self, key=(self.key + semitones) % 12)
        out = super().moved(semitones, idiom)
        return replace(out, lead=[replace(n, midi=n.midi + out.notes[0].midi - self.notes[0].midi) for n in self.lead])

    def into_another(self) -> list[Note]:
        """Its notes when another time through follows: the pickup leads there, and what there is gives way to it."""
        return give_way(self.notes, [replace(n, t=n.t + self.beats) for n in self.lead])


@dataclass(frozen=True)
class Brought:
    """A tune that was brought, as the synth has its own (tunes.Tune)."""
    name: str | None
    credit: dict | None
    key: str
    slots: tuple[int, ...]  # its scale, in half steps above the key note
    family: str | None  # how that is tuned (music.FAMILIES); None: as the state's is
    metre: int
    k: int  # its bars to one of the synth's
    bpm: float | None  # its own beats a minute; None: as the state has it
    swing: float | None
    melody: Laid
    chords: tuple[tuple[float, float, tuple[int, ...]], ...]  # from which beat, how long, and its notes: pitch classes, the bass first
    found: tuple[str, ...]  # what of it was not said
    basses: dict[float, int]  # explicit bass under a root-first chord, by beat
    in_key = tunes.Tune.in_key

    def chart(self, state: dict) -> list[dict]:
        """The chords of one time through, in the state's key, as a composition has them (ambient/form.py): these notes and no more."""
        names, up = music.spell(state["key"], self.slots), music.KEYS.index(state["key"]) - music.KEYS.index(self.key)
        out = []
        for i, (beat, beats, notes) in enumerate(self.chords):
            pitches = [(p + up) % 12 for p in notes]
            n = harmony.played_size(state["harmony"]["size"], (0.5 + 0.618034 * i) % 1, True)
            bass = (self.basses[beat] + up) % 12 if beat in self.basses else None
            out.append({"beat": beat, "beats": beats, **music.written_chord(pitches, names, bass),
                        "voices": min(5, len(pitches)) if n >= 3 else n, "item": item(state["key"], self.slots, pitches)})
        return out


# What is brought

def read(given) -> Brought:
    """A tune, checked and laid out."""
    if not isinstance(given, dict):
        raise Invalid(f'a tune is an object, such as {{ key: "G", chords: "G / C / | D / G /" }}, not {said(given)}')
    known(given, (*SAYS, *BESIDES), "a tune")
    if "key" not in given:
        raise Invalid('a tune needs its key: "G"')
    key, scale = in_words(given["key"])
    if scale and "scale" in given:
        raise Invalid(f"a tune's key says its scale, {said(given['key'])}, or its scale does: not both")
    slots = scale_of(scale or given.get("scale", "major"))
    if given.get("tuning") not in (None, *music.FAMILIES):
        raise Invalid(f"a tuning is one of {', '.join(music.FAMILIES)}, not {said(given['tuning'])}")
    metre = given.get("metre", 4)
    if isinstance(metre, bool) or metre not in harmony.METRES:
        raise Invalid(f"a tune's metre is {harmony.SAID} beats to the bar, not {said(metre)}: a bar that is longer or shorter is said in bars")
    bpm = given.get("tempo") if given.get("tempo") is None else asked.number(given["tempo"], "a tune's tempo", 20, 600)
    in_two = given.get("in_two")
    in_two = metre == 4 and (bpm or 0) > 150 if in_two is None else asked.yes_or_no(in_two, "in_two")
    if in_two and metre != 4:
        raise Invalid("only a tune in four can be felt in two")
    whole = Whole(metre)
    if "sections" in given:
        if no := [k for k in ("bars", "chords", "notes", "phrases", "parts") if k in given]:
            raise Invalid(f"a tune has sections, or else {no[0]} of its own: not both")
        whole.in_sections(given["sections"], given.get("form"))
    elif "form" in given:
        raise Invalid("a form is the order of a tune's sections, and it has none")
    else:
        whole.in_one(given)
    laid = whole.laid(music.KEYS.index(key))
    if not whole.chords:
        whole.found.append("chords")
        whole.chords = harmonise.chords(laid, slots, whole.lines)
    return Brought(
        text(given.get("name"), "a tune's name"), credit_of(given.get("credit")), key, slots, given.get("tuning"), metre, 2 if in_two else 1, bpm,
        None if given.get("swing") is None else asked.number(given["swing"], "a tune's swing", 0, 1), laid, lasting(whole.chords, laid.beats),
        tuple(x for x in ("bars", "parts", "phrases", "arrivals", "chords") if x in (*whole.found, *found_before(given))), whole.basses)


def inspect(tune) -> dict:
    """What the composer takes a tune for: one time through it as it is played, with all that was not said and that it found."""
    t = read(tune)
    m, lengths = t.melody, [b - a for a, b in zip(t.melody.lines, t.melody.lines[1:])]
    spans, parts, named = m.phrases(), m.part_bars(), music.spell(t.key, t.slots)

    def stretch(b0: int, b1: int) -> dict:
        return {"bar": b0, "bars": b1 - b0, "beat": m.line(b0), "beats": m.line(b1) - m.line(b0)}

    def note(n: Note) -> dict:
        return {**({"id": n.id} if n.how != "double" else {}), "beat": n.t, "beats": n.dur, "midi": n.midi, "how": n.how, **({"bend": n.bend} if n.bend else {})}
    land = [m.arrival(j) for j in range(len(spans))]
    return plain({
        "name": t.name, "credit": t.credit, "key": t.key, "scale": scale_name(t.slots), **({"tuning": t.family} if t.family else {}),
        "metre": t.metre, **({"tempo": t.bpm} if t.bpm else {}), **({"swing": t.swing} if t.swing is not None else {}), "in_two": t.k == 2,
        "bars": lengths if set(lengths) != {t.metre} else len(lengths), "beats": m.beats,
        "parts": [{"name": m.names[i], **stretch(*p), "phrases": [j for j, (b0, _) in enumerate(spans) if p[0] <= b0 < p[1]]} for i, p in enumerate(parts)],
        "phrases": [{"part": next(i for i, p in enumerate(parts) if p[0] <= b0 < p[1]), **stretch(b0, b1), "repeats": m.repeats(j),
                     "arrival": land[j].t if land[j] else None} for j, (b0, b1) in enumerate(spans)],
        "chords": [{"beat": beat, "beats": beats, **music.written_chord(list(pitches), named, t.basses.get(beat))} for beat, beats, pitches in t.chords],
        "notes": [note(n) for n in (*m.lead, *m.notes)], "found": list(t.found), **({"altered": tune["altered"]} if tune.get("altered") else {})})


CALLS = {"inspect": inspect}


def stated(state: dict, t: Brought, key: str | None = None) -> dict:
    """A state, as it is when it plays this tune: in the tune's key, or the one asked for, in its scale and metre, over its chords,
    at its tempo. Who plays, and what they have to accompany it, is as it was."""
    s = copy.deepcopy(state)
    s["melody"]["line"] = None  # the supplied score replaces any attached melody
    if t.family or list(t.slots) != music.slots_of(s["tones"]):
        s["tones"] = music.default_tones(t.slots, t.family or family_of(s["tones"]))
    s["key"] = key or t.key
    s["harmony"] |= {"style": "Loop", "metre": t.metre}
    loop = [{"chord": x["item"], "beats": x["beats"] / t.k,
             **({"bass": (x["bass"] - music.KEYS.index(s["key"])) % 12} if "bass" in x else {})} for x in t.chart(s)]
    if len(loop) <= harmony.MAX_LOOP and all(x["chord"] is not None and 0.25 <= x["beats"] <= 64 for x in loop):  # then the page has its chords too
        s["harmony"]["loop"] = loop
    if t.melody.notes:
        s["melody"]["style"] = "Tune"
    if t.bpm:
        s["shape"]["tempo"] = min(1.0, max(0.0, (t.bpm / t.k - 50) / 100))
    if t.swing is not None:
        s["shape"]["swing"] = t.swing
    return s


# One time through it

class Whole:
    """A tune while it is laid out, one stretch after another."""

    def __init__(self, metre: int):
        self.metre, self.lines, self.notes, self.lead, self.chords = metre, [0], [], [], []
        self.basses = {}
        self.cuts, self.lands, self.again, self.parts, self.names, self.found = [], [], [], [], [], []

    def in_one(self, d: dict) -> None:
        """A tune in one piece. Its parts are where it says."""
        self.add(d, "a tune")
        bars = len(self.lines) - 1
        parts = self.spans(d["parts"], "parts", 0, bars, ("name",)) if d.get("parts") is not None else [(0, bars, {})]
        if d.get("parts") is None:
            self.found.append("parts")
        self.parts, names = [b1 - b0 for b0, b1, _ in parts], [x.get("name") for _, _, x in parts]
        self.phrased(d.get("phrases"), parts, "phrases")
        if None in names:
            letters = breaks.Tune.letters(self.laid(0))
            names = [text(x, "a part's name") or letters[i] for i, x in enumerate(names)]
        self.names = names

    def in_sections(self, sections, form) -> None:
        """A tune in sections, played in the order that its form says."""
        if not isinstance(sections, dict) or not sections or not all(isinstance(s, dict) for s in sections.values()):
            raise Invalid(f'sections is an object, each by its name, {{ A: {{ notes, chords }}, B: {{ ... }} }}, not {said(sections)}')
        order = list(sections) if form is None else list(form) if isinstance(form, str) else form
        if not isinstance(order, list) or not order or not all(isinstance(x, str) for x in order):
            raise Invalid(f'a form is the names of its sections in the order that they are played, "AABB" or ["A", "A", "B", "B"], not {said(form)}')
        first: dict[str, int] = {}  # a section -> the first of its phrases, the first time
        played: dict[str, int] = {}
        for name in order:
            if name not in sections:
                raise Invalid(f"the form has a section {said(name)}, and there is none: there are {', '.join(sections)}")
            s, b0, p0, where = sections[name], len(self.lines) - 1, len(self.cuts), f"section {name}"
            known(s, (*STRETCH, "endings"), where)
            self.add(s, where)
            endings, nth, at = s.get("endings"), played.get(name, 0), self.lines[-1]
            played[name] = nth + 1
            land = None
            if endings is not None:
                if not isinstance(endings, list) or not endings or not all(isinstance(x, dict) for x in endings):
                    raise Invalid(f"the endings of {where} are a list, [{{ notes, chords }}, ...], not {said(endings)}")
                last = endings[min(nth, len(endings) - 1)]
                known(last, ("bars", "chords", "notes", "arrival"), f"an ending of {where}")
                self.add(last, f"an ending of {where}", b0)
                land = None if last.get("arrival") is None else at + asked.number(last["arrival"], "an arrival", 0, self.lines[-1] - at)
            b1 = len(self.lines) - 1
            self.parts.append(b1 - b0), self.names.append(name)
            self.phrased(s.get("phrases"), [(b0, b1, {})], f"the phrases of {where}", endings is not None)
            if land is not None:
                self.lands[-1] = land
            if name in first and len(self.cuts) - p0 <= (n := sum(b < first[name][1] for b, _ in self.cuts) - first[name][0]) and n:
                for j in range(p0, len(self.cuts)):  # as the first time
                    if self.again[j] is OWN:
                        self.again[j] = first[name][0] + j - p0
            first.setdefault(name, (p0, b1))
        if any(self.chords) and self.chords[0][0] > EPS:
            raise Invalid("the first section begins with a chord, if there are any")

    def add(self, d: dict, where: str, part: int = 0) -> None:
        """What one stretch says of its bars, its chords and its notes, after those before it."""
        at, b0 = self.lines[-1], len(self.lines) - 1
        notes = [note(x, where) for x in listed(d.get("notes"), f"the notes of {where}")]
        chart = d.get("chords")
        rows = None
        if isinstance(chart, str) or isinstance(chart, list) and chart and all(isinstance(x, str) for x in chart):
            rows = in_bars(chart.split("\n") if isinstance(chart, str) else chart, where)
        listed_chords = [] if rows is not None else [chord(x, where) for x in listed(chart, f"the chords of {where}")]
        for x, (beat, _, _) in zip(chart or [], listed_chords):
            if "bass" in x:
                self.basses[at + beat] = asked.whole(x["bass"], "a chord's bass", 0, 11)
        lengths = d.get("bars")
        if lengths is None:
            end = max([n.t + n.dur for n in notes if n.dur] + [n.t + 1 / 64 for n in notes] + [b + (n or 1 / 64) for b, n, _ in listed_chords], default=0)
            bars = len(rows) if rows is not None else math.ceil(round(end / self.metre, 6))
            if not bars:
                raise Invalid(f"{where} needs notes, chords or both")
            if bars * self.metre < end - EPS:
                raise Invalid(f"the chords of {where} are {bars} bars, and its notes go on to beat {number(end)}")
            lengths = [self.metre] * bars
            self.found.append("bars")
        elif isinstance(lengths, list):
            lengths = [asked.whole(x, f"the beats of a bar of {where}", 1, 16) for x in lengths]
        else:
            lengths = [self.metre] * asked.whole(lengths, f"the length of {where} in bars", 1, LONGEST)
        if not lengths:
            raise Invalid(f"{where} needs at least one bar")
        for beats in lengths:
            self.lines.append(self.lines[-1] + beats)
        if self.lines[-1] > LONGEST:
            raise Invalid(f"a tune has at most {LONGEST} beats")
        end = self.lines[-1] - at
        if rows is not None:
            if len(rows) != len(lengths):
                raise Invalid(f"{where} has {len(lengths)} bars, and its chords are {len(rows)}: | C / G / | is one bar")
            listed_chords = charted(rows, lengths, where)
        for beat, beats, pitches in listed_chords:
            if not -EPS <= beat < end - EPS:
                raise Invalid(f"a chord of {where} begins on beat {number(beat)}, and it goes from 0 to {end}")
            if beats and beat + beats > end + EPS:
                raise Invalid(f"a chord of {where} goes on until beat {number(beat + beats)}, and it ends at {end}")
        if listed_chords and not (at == 0 or self.chords) or self.chords and chart is None and not notes:
            raise Invalid(f"either every section has chords or none has: {where} {'has' if listed_chords else 'has none'}")
        if self.chords and not listed_chords and chart is None:
            raise Invalid(f"either every section has chords or none has: {where} has none")
        if at == 0 and listed_chords and min(b for b, _, _ in listed_chords) > EPS:
            raise Invalid(f"the first chord of {where} begins on beat 0")
        self.chords += [(at + beat, beats, pitches) for beat, beats, pitches in listed_chords]
        pickup = [n for n in notes if n.t < -EPS]
        if late := next((n for n in notes if n.t >= end - EPS), None):
            raise Invalid(f"a note of {where} begins on beat {number(late.t)}, and it ends at {end}")
        if pickup:
            if at:
                self.fits(pickup, b0, where)
                self.notes = give_way(self.notes, [replace(n, t=n.t + at) for n in pickup])
            else:
                self.lead = pickup
        self.notes += [replace(n, t=n.t + at) for n in notes if n.t >= -EPS]

    def fits(self, pickup: list[Note], b: int, where: str) -> None:
        """A pickup is in the last bar before bar b, and no longer than that."""
        if min(n.t for n in pickup) < self.lines[b - 1] - self.lines[b] - EPS:
            raise Invalid(f"the pickup of {where} is longer than the bar before it, {self.lines[b] - self.lines[b - 1]} beats: what is a bar or more is a bar of its own")

    def spans(self, given, what: str, b0: int, b1: int, may: tuple, stretches: bool = False) -> list[tuple[int, int, dict]]:
        """Stretches of bars, one after another from bar b0 to b1: how many bars each has, or on which beat it begins."""
        x = listed(given, what)
        if not x:
            raise Invalid(f"{what} is a list with at least one, not {said(given)}")
        if all(isinstance(n, (int, float)) for n in x):
            sizes = [asked.whole(n, f"the bars in {what}", 1, LONGEST) for n in x]
            starts = [b0 + sum(sizes[:i]) for i in range(len(sizes))]
            if sum(sizes) != b1 - b0 and not (stretches and starts[-1] < b1):
                raise Invalid(f"{what} are {sum(sizes)} bars, and there are {b1 - b0}")
            return [(a, b, {}) for a, b in zip(starts, [*starts[1:], b1])]
        at, starts = self.lines[b0], []
        for i, e in enumerate(x):
            if not isinstance(e, dict) or "beat" not in e:
                raise Invalid(f"{what} are numbers of bars, or objects that say on which beat each begins, {{ beat: 16 }}, not {said(e)}")
            known(e, ("beat", *may, "beats", "bar", "bars", "part", "start", "duration", "repeats", "phrases"), what)
            beat = at + asked.number(e["beat"], f"a beat of {what}", 0, LONGEST)
            if beat not in self.lines[b0:b1]:
                raise Invalid(f"{what} begin where a bar does, and none does on beat {number(beat - at)}")
            starts.append(self.lines.index(beat))
        if starts[0] != b0 or starts != sorted(set(starts)):
            raise Invalid(f"{what} go on one after another from beat 0, not from {', '.join(number(e['beat']) for e in x)}")
        return [(a, b, e) for a, b, e in zip(starts, [*starts[1:], b1], x)]

    def phrased(self, given, parts: list, what: str, stretches: bool = False) -> None:
        """The phrases of these parts: as they are given, or four bars each, and what is left over goes to the last of its part."""
        if given is None:
            self.found.append("phrases")
            for b0, b1, _ in parts:
                starts = [b0 + 4 * i for i in range(max(1, (b1 - b0) // 4))]
                self.cuts += zip(starts, [*starts[1:], b1])
        else:
            b0, own, before = parts[0][0], len(self.cuts), self.lines[parts[0][0]]
            for b0, b1, e in self.spans(given, what, b0, parts[-1][1], ("arrival",), stretches):
                self.cuts.append((b0, b1))
                self.lands.append(None if e.get("arrival") is None else before + asked.number(e["arrival"], "an arrival", 0, LONGEST))
                if e.get("repeats") is not None:
                    self.again.append(own + asked.whole(e["repeats"], "the phrase that a phrase repeats", 0, len(self.cuts) - own - 2) if len(self.cuts) - own > 1 else None)
                else:
                    self.again.append(None if "repeats" in e else OWN)
        self.lands += [None] * (len(self.cuts) - len(self.lands))
        self.again += [OWN] * (len(self.cuts) - len(self.again))

    def laid(self, key: int) -> Laid:
        """All of it."""
        notes = one_line([*self.lead, *self.notes], self.lines[-1])
        out = Laid(key, len(self.lines) - 1, self.metre, tuple(self.parts), [n for n in notes if n.t >= -EPS], 4, tuple(self.lines), tuple(self.cuts),
                   tuple(self.lands), tuple(self.again), tuple(self.names), [n for n in notes if n.t < -EPS])
        if self.lead:
            self.fits(self.lead, len(self.lines) - 1, "a tune")  # there it is again
            if not out.notes:
                raise Invalid("a tune has more notes than its pickup")
        for j, beat in enumerate(self.lands):
            t0, t1 = out.span(j)
            if beat is not None and not any(abs(n.t - beat) < EPS and t0 - EPS <= n.t < t1 - EPS for n in out.melody):
                raise Invalid(f"the phrase from beat {t0} to {t1} lands on beat {number(beat)}, and no note of its melody begins there")
        if notes and None in self.lands and "arrivals" not in self.found:
            self.found.append("arrivals")
        return out


# Its notes

def note(x, where: str) -> Note:
    """{ beat, beats, midi, how, bend, id }, or [beat, beats, midi, how, bend]."""
    if isinstance(x, list):
        x = dict(zip(("beat", "beats", "midi", "how", "bend"), x)) if 3 <= len(x) <= 5 else x
    if not isinstance(x, dict) or "beat" not in x or "midi" not in x:
        raise Invalid(f"a note of {where} is an object, {{ beat: 0, beats: 1, midi: 62 }}, or [0, 1, 62], not {said(x)}")
    known(x, ("beat", "beats", "midi", "how", "bend", "id"), "a note")
    how = x.get("how", "pick")
    if how not in HOWS:
        raise Invalid(f"how a note is played is one of {', '.join(HOWS)}, not {said(how)}")
    if x.get("bend") and how != "slide-in":
        raise Invalid("a bend is for a note that is slid into: how: \"slide-in\"")
    name = x.get("id", "")
    if name and not (isinstance(name, str) and re.fullmatch(r"\d+(\.\d+)?(:\d+)?", name)):
        raise Invalid(f'a note\'s id is the beat that a performance names it by, "17.5", not {said(name)}')
    beats = 0.0 if x.get("beats") is None else asked.number(x["beats"], "a note's beats", 1 / 64, 256)
    return Note(asked.number(x["beat"], "a note's beat", -16, LONGEST), beats, asked.whole(x["midi"], "midi", 12, 120), how,
                (asked.whole(x.get("bend") or 2, "bend", 1, 12)) if how == "slide-in" else 0, id=name)


def one_line(notes: list[Note], end: int) -> list[Note]:
    """The notes in their order, as one melody: of those that begin together the highest is the melody's, and the others go along
    with it. One that does not say how long it is lasts until the next begins. Each has a name: its own, or its beat's."""
    together: dict[float, list[Note]] = {}
    for n in sorted(notes, key=lambda n: (n.t, n.how == "double", -n.midi)):
        together.setdefault(round(n.t, 6), []).append(n)
    starts, out = sorted(together), []
    into = next((t for t in starts if t < 0), 0)  # where the pickup begins: what is there in the last bar gives way to it, its name too
    taken = {side: {n[0].id: t for t, n in together.items() if n[0].id and (t < 0) == side} for side in (True, False)}
    for t, then in zip(starts, [*starts[1:], end]):
        main, *others = together[t]
        if main.how == "double":
            raise Invalid(f"the note on beat {number(t)} goes along with another (how: \"double\"), and there is none")
        if len({n.midi for n in together[t]}) <= len(others):
            raise Invalid(f"two notes on beat {number(t)} are the same")
        there = taken[t < 0]
        if main.id and there[main.id] != t:
            raise Invalid(f"two notes have the id {said(main.id)}")
        others_there = {i for i, at in taken[False].items() if at < end + into} if t < 0 else ()
        name = main.id or numbered(number(t if t >= 0 else t + end), {*there, *others_there})
        there[name] = t
        lasts = lambda n: n.dur or round(then - t, 6)
        out.append(replace(main, t=t, dur=lasts(main), id=name))
        out += [replace(n, t=t, dur=lasts(n), how="double", bend=0, id=f"{name}:double" + (f":{i}" if i > 1 else "")) for i, n in enumerate(others, 1)]
    return out


def numbered(name: str, taken) -> str:
    """The name, or if that is another's, with a number."""
    return next(x for x in (name if i == 1 else f"{name}:{i}" for i in count(1)) if x not in taken)


def give_way(notes: list[Note], pickup: list[Note]) -> list[Note]:
    """Notes, and a pickup that comes at their end: what there is by then is over."""
    if not pickup:
        return notes
    start = min(n.t for n in pickup)
    return [replace(n, dur=min(n.dur, start - n.t) if n.dur else 0.0) for n in notes if n.t < start - EPS] + pickup


# Its chords

KINDS = {name.replace("♭", "b").replace("♯", "#"): rel for rel, name in music.CHORD_SYMBOLS.items() if " " not in name and not name.startswith("(")} | {
    "min": (0, 3, 7), "-": (0, 3, 7), "maj": (0, 4, 7), "M": (0, 4, 7), "sus": (0, 5, 7), "+": (0, 4, 8), "°": (0, 3, 6), "o": (0, 3, 6), "M7": (0, 4, 7, 11),
    "min7": (0, 3, 7, 10), "-7": (0, 3, 7, 10), "°7": (0, 3, 6, 9), "o7": (0, 3, 6, 9), "ø": (0, 3, 6, 10), "ø7": (0, 3, 6, 10), "m7b5": (0, 3, 6, 10),
    "+7": (0, 4, 8, 10), "5": (0, 7), "69": (0, 2, 4, 7, 9)}
NAMED = re.compile(r"([A-G])([#b]?)(.*?)(?:/([A-G])([#b]?))?")
PCS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def named(name) -> tuple[int, ...]:
    """A chord's notes from its name, pitch classes: root, third, fifth and what comes on top of them. In G/B, B is the first."""
    m = NAMED.fullmatch(name.strip().replace("♭", "b").replace("♯", "#")) if isinstance(name, str) else None
    if m is None or m[3] not in KINDS:
        raise Invalid(f'there is no chord {said(name)}: a chord is named as in a chart, "G", "F#m7", "D7" or "G/B", or it says its pitches')
    root, rel = PCS[m[1]] + {"#": 1, "b": -1, "": 0}[m[2]], KINDS[m[3]]
    third = [x for x in (4, 3) if x in rel][:1] or [x for x in (5, 2) if x in rel][:1]
    fifth = [x for x in (7, 8, 6) if x in rel][:1]
    notes = [(root + x) % 12 for x in (0, *third, *fifth, *(x for x in (10, 11, 9, 2, 1, 3, 5, 6, 8) if x in rel and x not in (*third, *fifth)))]
    if m[4]:
        bass = (PCS[m[4]] + {"#": 1, "b": -1, "": 0}[m[5]]) % 12
        notes = [bass, *(x for x in notes if x != bass)]
    return tuple(notes)


def chord(x, where: str) -> tuple[float, float | None, tuple[int, ...]]:
    """{ beat, beats, name, pitches }: the pitches, if they are there."""
    if not isinstance(x, dict) or "beat" not in x or not ("name" in x or "pitches" in x):
        raise Invalid(f'a chord of {where} is an object, {{ beat: 0, beats: 4, name: "G" }}, not {said(x)}')
    known(x, ("beat", "beats", "name", "pitches", "bass"), "a chord")
    notes = x.get("pitches")
    if notes is not None:
        if not isinstance(notes, list) or not 1 <= len(notes) <= 7:
            raise Invalid(f"a chord's pitches are a list, 0 (C) to 11 (B), the bass first, not {said(notes)}")
        notes = tuple(dict.fromkeys(asked.whole(p, "a chord's pitch", 0, 11) for p in notes))
    return (on_a_half(asked.number(x["beat"], "a chord's beat", 0, LONGEST)),
            None if x.get("beats") is None else on_a_half(asked.number(x["beats"], "a chord's beats", 0.5, LONGEST)), notes or named(x["name"]))


def on_a_half(x: float) -> float:
    if abs(2 * x - round(2 * x)) > EPS:
        raise Invalid(f"a chord begins and ends on a beat or half way to the next, not on {number(x)}")
    return round(2 * x) / 2


def in_bars(chart: list[str], where: str) -> list[list[str]]:
    """A chart's bars, each as its signs: from its rows, or from its bars one by one."""
    rows = [re.sub(r"\|{2,}", "|", row.strip()).strip("| ") for row in chart]
    out = [bar.split() for row in rows if row for bar in row.split("|")]
    if [] in out:
        raise Invalid(f"bar {out.index([])} in the chords of {where} is empty: \"/\" is a chord that goes on, and \"%\" the bar before again")
    return out


def charted(rows: list[list[str]], lengths: list[int], where: str) -> list:
    """Chords from a chart, bar by bar. A bar's signs share its beats: | C / G / |, and "/" is the chord that goes on. "%" is the bar
    before once more."""
    out, at, rows = [], 0.0, list(rows)
    for i, beats in enumerate(lengths):
        if rows[i] == ["%"]:
            if not i or lengths[i - 1] != beats:
                raise Invalid(f"\"%\" is the bar before again, and bar {i} of {where} has none before it that is as long")
            rows[i] = rows[i - 1]
        signs = rows[i]
        shares = [2, 1] if beats == 3 and len(signs) == 2 else [beats / len(signs)] * len(signs)
        if abs(2 * shares[0] - round(2 * shares[0])) > EPS:
            raise Invalid(f"bar {i} of {where} has {beats} beats and {len(signs)} chords or signs, | {' '.join(signs)} |: write it beat by beat, with \"/\" where the chord goes on")
        for sign, share in zip(signs, shares):
            if sign != "/":
                out.append((at, None, named(sign)))
            at += share
    return out


def lasting(chords: list, end: int) -> tuple:
    """The chords, each until the next one comes."""
    chords = sorted(chords, key=lambda x: x[0])
    starts = [x[0] for x in chords]
    for (beat, beats, _), then in zip(chords, [*starts[1:], end]):
        if then - beat < EPS:
            raise Invalid(f"two chords begin on beat {number(beat)}")
        if beats and beat + beats > then + EPS:
            raise Invalid(f"the chord on beat {number(beat)} goes on for {number(beats)} beats, and the next comes on beat {number(then)}")
    return tuple((beat, then - beat, pitches) for (beat, _, pitches), then in zip(chords, [*starts[1:], end]))


def item(key: str, slots, pitches: list[int]):
    """A chord as a loop has it (ambient/harmony.py), if that is these notes; None if not."""
    try:
        x = harmony.chord_item(music.chord_symbol(pitches, music.spell(key, slots)).replace("♭5", "b5"), key, slots)
        return x if set(harmony.build(key, slots, x, max(3, len(pitches)), True, None)) == set(pitches) else None
    except (ValueError, AttributeError):
        return None


# What it says of itself

def in_words(x) -> tuple[str, str | None]:
    """A key with its scale, "Am" or "A dorian", or by itself."""
    m = re.fullmatch(r"\s*([A-G][#b♯♭]?)(m|\s+\S.*?)?\s*", x) if isinstance(x, str) else None
    if m is None:
        raise Invalid(f'a tune\'s key is a note, "G" or "Bb", or that and its scale, "Am" or "A dorian": not {said(x)}')
    scale = {None: None, "m": "minor"}.get(m[2], (m[2] or "").strip().lower().replace(" ", "_"))
    return key_of(m[1]), scale


def key_of(x) -> str:
    name = x.strip().replace("♭", "b").replace("♯", "#") if isinstance(x, str) else x
    name = FLATS.get(name, name) if isinstance(name, str) else name
    if name not in music.KEYS:
        raise Invalid(f'a key is a note, "G" or "Bb", not {said(x)}')
    return name


def scale_of(x) -> tuple[int, ...]:
    if isinstance(x, str) and x in music.SCALES:
        return tuple(music.preset_slots(x))
    if isinstance(x, list) and x:
        return tuple(sorted({0, *(asked.whole(s, "a scale's note, in half steps above the key,", 0, 11) for s in x)}))
    raise Invalid(f"a scale is one of {', '.join(music.SCALES)}, or its notes in half steps above the key, [0, 2, 4, 5, 7, 9, 10], not {said(x)}")


def scale_name(slots) -> str | list[int]:
    return next((name for name in music.SCALES if music.preset_slots(name) == list(slots)), list(slots))


def credit_of(x) -> dict | None:
    if x is None or isinstance(x, str):
        return x and {"text": x, "terms": None, "url": None}
    if not isinstance(x, dict) or not isinstance(x.get("text"), str):
        raise Invalid(f"a credit is who made it, in words, or {{ text, terms, url }}, not {said(x)}")
    known(x, CREDIT, "a credit")
    return {k: text(x.get(k), f"a credit's {k}") for k in CREDIT}


def found_before(d: dict) -> list:
    """What `inspect` had found, if this comes from there."""
    return [x for x in d.get("found") or () if isinstance(x, str)] if isinstance(d.get("found"), list) else []


def text(x, what: str) -> str | None:
    if x is not None and not isinstance(x, str):
        raise Invalid(f"{what} is words, not {said(x)}")
    return x


def listed(x, what: str) -> list:
    if x is not None and not isinstance(x, list):
        raise Invalid(f"{what} are a list, not {said(x)}")
    return x or []


def known(x: dict, may: tuple, what: str) -> None:
    for k in x:
        if k not in may:
            raise Invalid(f"{what} has no {k}: there are {', '.join(m for m in may if m not in BESIDES)}")


