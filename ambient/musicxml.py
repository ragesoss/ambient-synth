"""A score that somebody brings (MusicXML, as notation programs write it), as a tune like the others (ambient/tunes.py).

One time through it as it is played: its repeats and endings written out, one melody, a chart, and bars that are all of three beats or
all of four. What a score has and a tune here has not is made to fit:

- the melody is one part's, its first voice, and of notes together the highest;
- two bars of 2/4 are one of four beats, and so are two of 6/8, whose beats are in three; a bar that is shorter than the others waits;
- the chords are the score's symbols; if it has none they are found (ambient/harmonise.py), from what all its parts play;
- what a score does not say (its tempo, whether it is in major or in minor) is taken for what is most likely.

Nothing here is sent anywhere: this runs in the browser of whoever has the file.
"""

import io
import math
import re
import zipfile
from collections import Counter
from dataclasses import dataclass, field, replace
from fractions import Fraction
from pathlib import PurePath
from xml.etree import ElementTree

from . import breaks, harmonise, harmony, music, tunes
from .breaks import EPS
from .state import Invalid

MOST_BYTES = 12_000_000  # of XML
MOST_BARS = 128  # of a tune, one time through
SECTION = 8  # bars: how long the parts of a tune are that does not say where they begin

STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
# MusicXML's kinds of chord, as harmony.KINDS has them. The rest are major or minor by their third
KINDS = {"dominant": "7", "major-seventh": "maj7", "minor-seventh": "m7", "diminished": "dim", "diminished-seventh": "dim", "half-diminished": "m7♭5",
         "major-minor": "mmaj7", "major-sixth": "6", "minor-sixth": "m6", "dominant-ninth": "9", "major-ninth": "maj7", "minor-ninth": "m7",
         "dominant-11th": "7", "major-11th": "maj7", "minor-11th": "m7", "dominant-13th": "7", "major-13th": "maj7", "minor-13th": "m7",
         "minor": "min", "augmented-seventh": "7"}
PLAIN = {"maj": "", "min": "m", "7": "7", "m7": "m7", "maj7": "maj7", "dim": "dim", "m7♭5": "m7b5"}  # as a chart's letter names say them
LEADS = re.compile(r"melod|lead|vocal|voice|sing|sopran|tune|cant|fiddle|violin|flute|whistle", re.I)
LOW = re.compile(r"bass|cello|tuba|tromb|left|accomp|drum|percuss|chord|guitar 2|violin (2|ii)\b", re.I)
MODES = {"major": 0, "ionian": 0, "dorian": 2, "phrygian": 4, "lydian": 5, "mixolydian": 7, "minor": 9, "aeolian": 9, "locrian": 11}
LIKELY = {"major": 1.5, "minor": 1.2, "mixolydian": 0.0, "dorian": 0.0}  # what a key signature stands for, before the tune is looked at


@dataclass
class Sound:
    """A note as the score has it, in quarters from its bar's beginning."""
    t: Fraction
    dur: Fraction
    midi: int
    voice: tuple  # its staff and its voice
    begins: bool = True  # not tied to the one before
    goes_on: bool = False


@dataclass
class Bar:
    """What all the parts have in one bar."""
    long: Fraction = Fraction(0)  # quarters, as it is filled
    time: tuple[int, int] = (4, 4)
    notes: dict[int, list[Sound]] = field(default_factory=dict)  # by part
    chords: dict[int, list[tuple]] = field(default_factory=dict)  # by part: (when, root, kind, bass)
    keys: dict[int, tuple[int, str | None]] = field(default_factory=dict)  # by part: sharps and mode, as it sounds
    tempo: float | None = None  # quarters a minute
    swing: float | None = None  # straight to triplets
    forward: bool = False
    backward: int = 0  # how often it is played
    ending: frozenset = frozenset()
    last_ending: bool = False  # the last of the endings that go together
    all_endings: frozenset = frozenset()
    begins: bool = False  # a double bar line or a rehearsal mark before it
    ends: bool = False  # and one after
    segno: bool = False
    coda: bool = False
    to_coda: bool = False
    fine: bool = False
    back: str = ""  # "capo" or "segno"


@dataclass
class Brought:
    tune: tunes.Tune
    parts: list[str]  # who could have the melody
    part: int  # who has it
    says: dict  # for the page: its bars and metre, where its chords are from, what was left out


def read(data: bytes, file: str = "", part: int | None = None) -> Brought:
    """A score as a tune. `part`: whose melody, one of the parts that have notes; none: the likeliest."""
    root = _xml(data)
    names, bars = _bars(root)
    pitched = [i for i in range(len(names)) if any(b.notes.get(i) for b in bars)]
    if not pitched:
        raise Invalid("there are no notes in this score")
    if part is not None and not (isinstance(part, int) and 0 <= part < len(pitched)):
        raise Invalid(f"the melody is one of the parts 0 to {len(pitched) - 1}")
    lyrics = {i for i, p in enumerate(root.findall("part")) if p.find("measure/note/lyric") is not None}
    whose = pitched[part] if part is not None else max(pitched, key=lambda i: _leads(names[i], i in lyrics, bars, i))
    left_out = []
    order = _order(bars)
    if _pickup_before_repeat(bars, order, whose):
        # The loop already ends with these notes. Keep the opening directions.
        bars[1].tempo = bars[0].tempo or bars[1].tempo
        if bars[0].swing is not None:
            bars[1].swing = bars[0].swing
        order = order[1:len(bars)]
    tune = _Tune(bars, order, whose)
    # The player already repeats the entire score. Keep internal repeats, alternate endings and written-out returns.
    if tune.bars <= MOST_BARS and bars[-1].backward and order == list(range(len(bars))) * 2:
        tune = _Tune(bars, order[:len(bars)], whose)
    elif tune.bars > MOST_BARS:
        once = _Tune(bars, _once(bars), whose)
        if once.bars < tune.bars:
            tune = once
            left_out.append("its repeats")
    if tune.bars > MOST_BARS:
        left_out.append(f"what comes after bar {tune.cut(MOST_BARS)}")
    name, credit = _named(root, file)
    # A named part can ask for the same lead as a catalog score. A generic staff name leaves the choice to the band.
    lead = next((v for v in tunes.LEADS if v.casefold() == names[whose].casefold()), None)
    out, says = tune.made(name, credit, lead)
    return Brought(out, _told_apart([names[i] for i in pitched]), pitched.index(whose), {**says, "left_out": left_out})


# The file

def _xml(data: bytes) -> ElementTree.Element:
    if data[:4] == b"PK\x03\x04":
        data = _unzipped(data)
    if len(data) > MOST_BYTES:
        raise Invalid(f"this file is too large: {len(data) / 1e6:.0f} MB, and {MOST_BYTES / 1e6:.0f} is the most")
    if b"<!ENTITY" in data.replace(b"\0", b""):
        raise Invalid("this is not a score that a notation program has written")
    try:
        root = ElementTree.fromstring(data)
    except (ElementTree.ParseError, ValueError, LookupError):
        raise Invalid("this is not MusicXML. In a notation program it is under File, Export: .musicxml, .xml or .mxl") from None
    for e in root.iter():
        if isinstance(e.tag, str) and "}" in e.tag:
            e.tag = e.tag.split("}", 1)[1]
    if root.tag == "score-timewise":  # bar by bar, and in each bar the parts
        parts: dict[str, ElementTree.Element] = {}
        for m in root.findall("measure"):
            for p in m.findall("part"):
                own = parts.setdefault(p.get("id", ""), ElementTree.Element("part", p.attrib))
                bar = ElementTree.SubElement(own, "measure", m.attrib)
                bar.extend(list(p))
        root.extend(parts.values())
        root.tag = "score-partwise"
    if root.tag != "score-partwise":
        raise Invalid("this is XML, but not a score: MusicXML is what is needed")
    return root


def _unzipped(data: bytes) -> bytes:
    """The score in an .mxl file: the one that its container names, or the first there is."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = [n for n in z.namelist() if not n.startswith("META-INF/") and n.lower().endswith((".xml", ".musicxml"))]
            if "META-INF/container.xml" in z.namelist() and z.getinfo("META-INF/container.xml").file_size < 100_000:
                said = re.findall(rb"full-path\s*=\s*[\"']([^\"']+)", z.read("META-INF/container.xml"))
                names = [n for n in (s.decode("utf-8", "replace") for s in said) if n in names] + names
            if not names and any(n.lower().endswith(".mscx") for n in z.namelist()):
                raise Invalid("this is MuseScore's own file. MusicXML is what is needed: in MuseScore it is under File, Export")
            if not names:
                raise Invalid("there is no score in this file")
            if z.getinfo(names[0]).file_size > MOST_BYTES:
                raise Invalid(f"this score is too large: {MOST_BYTES / 1e6:.0f} MB is the most")
            return z.read(names[0])
    except (zipfile.BadZipFile, NotImplementedError, RuntimeError, OSError, EOFError):
        raise Invalid("this file is damaged, or not a score") from None


def _number(text: str | None, otherwise=None) -> Fraction | None:
    try:
        return Fraction((text or "").strip())
    except (ValueError, ZeroDivisionError):
        return otherwise


def _bars(root) -> tuple[list[str], list[Bar]]:
    """Each part's name, and what is in the bars."""
    said = {p.get("id"): (p.findtext("part-name") or "").strip() for p in root.findall("part-list/score-part")}
    parts = root.findall("part")
    bars: list[Bar] = [Bar() for _ in range(max((len(p.findall("measure")) for p in parts), default=0))]
    for i, p in enumerate(parts):
        _part(i, p, bars)
    if len(bars) > 5000:
        raise Invalid("this score is too long")
    time = next((b.time for b in bars if b.time), (4, 4))
    for b in bars:
        time = b.time = b.time or time
    # the endings that go together: bars with one, next to each other
    i = 0
    while i < len(bars):
        j = i
        while j < len(bars) and bars[j].ending:
            j += 1
        for b in bars[i:j]:
            b.all_endings = frozenset().union(*(x.ending for x in bars[i:j]))
            b.last_ending = b.ending == bars[j - 1].ending and b.all_endings != {1}  # (a first ending by itself is left out the second time)
        i = max(j, i + 1)
    codas = [i for i, b in enumerate(bars) if b.coda]
    if len(codas) > 1 and not any(b.to_coda for b in bars):  # the first of two signs says where to leave
        bars[codas[0]].to_coda, bars[codas[0]].coda = True, False
    return [said.get(p.get("id")) or f"Part {i + 1}" for i, p in enumerate(parts)], bars


def _part(i: int, part, bars: list[Bar]) -> None:
    """One part's bars, put with the others'."""
    divisions, up, time, key, ending = Fraction(1), 0, None, None, frozenset()
    for bar, m in zip(bars, part.findall("measure")):
        at = last = longest = Fraction(0)
        for e in m:
            tag = e.tag
            if tag == "note":
                if e.find("grace") is not None:
                    continue
                dur = _number(e.findtext("duration"), Fraction(0)) / divisions
                t = last if e.find("chord") is not None else at
                if e.find("chord") is None:
                    last, at = at, at + dur
                    longest = max(longest, at)
                p = e.find("pitch")
                if p is None or e.find("cue") is not None or dur <= 0 or p.findtext("step", "").strip() not in STEPS:
                    continue
                midi = (STEPS[p.findtext("step").strip()] + round(float(_number(p.findtext("alter"), 0))) + 12 * (int(_number(p.findtext("octave"), 4)) + 1) + up)
                ties = {x.get("type") for x in e.findall("tie")}
                voice = (int(_number(e.findtext("staff"), 1)), (e.findtext("voice") or "1").strip().zfill(3))
                bar.notes.setdefault(i, []).append(Sound(t, dur, midi, voice, "stop" not in ties, "start" in ties))
            elif tag in ("backup", "forward"):
                dur = _number(e.findtext("duration"), Fraction(0)) / divisions
                at = max(Fraction(0), at + (dur if tag == "forward" else -dur))
                longest = max(longest, at)
            elif tag == "attributes":
                divisions = _number(e.findtext("divisions")) or divisions
                for x in e.findall("transpose"):
                    up = int(_number(x.findtext("chromatic"), 0)) + 12 * int(_number(x.findtext("octave-change"), 0))
                if (x := e.find("time")) is not None and x.find("beats") is not None:
                    beats, kind = sum((_number(n, Fraction(0)) for n in x.findtext("beats").split("+")), Fraction(0)), _number(x.findtext("beat-type"), Fraction(4))
                    time = (int(beats), int(kind)) if beats >= 1 and kind >= 1 else time
                if (x := e.find("key")) is not None and x.find("fifths") is not None:
                    key = (int(_number(x.findtext("fifths"), 0)), (x.findtext("mode") or "").strip().lower() or None)
            elif tag == "harmony":
                _harmony(e, at + _number(e.findtext("offset"), Fraction(0)) / divisions, up, bar.chords.setdefault(i, []))
            elif tag == "direction":
                _direction(e, bar)
            elif tag == "sound":
                _sound(e, bar)
            elif tag == "barline":
                ending = _barline(e, bar, ending)
        bar.long = max(bar.long, longest)
        if ending is None:  # it ended with this bar
            ending = frozenset()
        bar.time = time if i == 0 or bar.time is None else bar.time
        if key:  # as it sounds: a clarinet in B flat reads a key two sharps up
            bar.keys[i] = (key[0] + 7 * (up % 12), key[1])


def _harmony(e, t: Fraction, up: int, into: list) -> None:
    def pitch(which):
        step = e.findtext(f"{which}/{which}-step", "").strip()
        if step in STEPS:
            return (STEPS[step] + round(_number(e.findtext(f"{which}/{which}-alter"), 0)) + up) % 12
        return None

    pc, kind = pitch("root"), (e.findtext("kind") or "major").strip()
    if kind == "none":
        return  # no chord: the one before goes on
    if pc is None:
        return
    its = KINDS.get(kind, "maj")
    if kind in ("power", "pedal", "other"):
        its = None
    flat_nine = any(d.findtext("degree-value", "").strip() == "9" and _number(d.findtext("degree-alter"), 0) == -1 for d in e.findall("degree"))
    into.append((max(Fraction(0), t), pc, "7♭9" if its in ("7", "9") and flat_nine else its, pitch("bass")))


def _direction(e, bar: Bar) -> None:
    for x in e.findall("direction-type/*"):
        said = " ".join("".join(x.itertext()).split()).lower()
        if x.tag == "rehearsal":
            bar.begins = True
        elif x.tag == "segno":
            bar.segno = True
        elif x.tag == "coda":
            bar.coda = True
        elif x.tag == "metronome" and bar.tempo is None:
            per, unit = _number(re.sub(r"[^\d.]", "", x.findtext("per-minute") or "")), (x.findtext("beat-unit") or "quarter").strip()
            long = {"whole": 4, "half": 2, "quarter": 1, "eighth": Fraction(1, 2), "16th": Fraction(1, 4)}.get(unit)
            if per and long:
                bar.tempo = float(per * long * (Fraction(3, 2) if x.find("beat-unit-dot") is not None else 1))
        elif x.tag == "words":
            if re.match(r"d\. ?c\.|da capo", said):
                bar.back = "capo"
            elif re.match(r"d\. ?s\.|dal segno", said):
                bar.back = "segno"
            elif said.strip(". ") == "fine":
                bar.fine = True
            elif re.match(r"to coda", said):
                bar.to_coda = True
    for x in e.findall("sound"):
        _sound(x, bar)


def _sound(e, bar: Bar) -> None:
    if (swing := e.find("swing")) is not None:
        first, second = (_number(swing.findtext(x), 0) for x in ("first", "second"))
        if swing.find("straight") is not None:
            bar.swing = 0.0
        elif first > 0 and second > 0:
            # First:second ranges from 1:1 to 2:1. The player delays the offbeat by up to a third of a step.
            bar.swing = float(max(0, min(1, 3 * (first - second) / (first + second))))
    tempo = _number(e.get("tempo"))
    if tempo and tempo > 0:
        bar.tempo = float(tempo)
    bar.segno |= e.get("segno") is not None
    bar.coda |= e.get("coda") is not None
    bar.to_coda |= e.get("tocoda") is not None
    bar.fine |= e.get("fine") is not None
    bar.back = "capo" if e.get("dacapo") == "yes" else "segno" if e.get("dalsegno") is not None else bar.back


def _barline(e, bar: Bar, ending: frozenset | None) -> frozenset | None:
    """What a bar line says. Gives the ending that goes on after it: None if one stops with this bar."""
    left, style = e.get("location") == "left", (e.findtext("bar-style") or "").strip()
    if style in ("light-light", "light-heavy", "heavy-light", "heavy-heavy"):
        if left:
            bar.begins = True
        else:
            bar.ends = True
    if (x := e.find("repeat")) is not None:
        if x.get("direction") == "forward":
            bar.forward = True
        else:
            bar.backward = max(bar.backward, 2, min(8, int(_number(x.get("times"), 2))))
    if (x := e.find("ending")) is not None:
        if x.get("type") == "start":
            ending = frozenset(int(n) for n in re.findall(r"\d+", x.get("number", ""))) or frozenset({1})
            bar.ending = ending
        else:
            bar.ending = bar.ending or ending or frozenset()
            return None
    elif ending:
        bar.ending = ending
    return ending


# The order in which it is played

def _order(bars: list[Bar]) -> list[int]:
    """Its bars, one after another, with the repeats, the endings, and da capo or dal segno."""
    out, i, start, time, again = [], 0, 0, 1, False
    segno = next((j for j, b in enumerate(bars) if b.segno), 0)
    coda = next((j for j, b in enumerate(bars) if b.coda), None)
    while i < len(bars) and len(out) < 4 * MOST_BARS + 200:
        b = bars[i]
        if b.forward and start != i:
            start, time = i, 1
        if b.ending and not (b.last_ending if again or time not in b.all_endings else time in b.ending):
            i += 1
            if b.all_endings == {1} and not (i < len(bars) and bars[i].ending):
                start, time = i, 1
            continue
        out.append(i)
        if again and b.fine:
            break
        if again and b.to_coda and coda is not None and coda > i:
            i, again = coda, True
            continue
        if b.backward and not again and time < (max(2, *b.all_endings) if b.ending else b.backward):
            i, time = start, time + 1
            continue
        if b.backward or b.last_ending and not (i + 1 < len(bars) and bars[i + 1].ending):
            start, time = i + 1, 1
        if b.back and not again:
            i, again = segno if b.back == "segno" else 0, True
            continue
        i += 1
    return out


def _pickup_before_repeat(bars: list[Bar], order: list[int], part: int) -> bool:
    """A pickup padded with rests before a single repeated body, also written at its end."""
    if len(bars) < 3 or not bars[1].forward or not bars[-1].backward or order != [0] + list(range(1, len(bars))) * 2:
        return False
    first, last = bars[0], bars[-1]
    if first.chords or set(first.notes) != {part} or first.time != last.time or first.long != last.long:
        return False
    pickup = first.notes[part]
    start = min(n.t for n in pickup)
    return (start > 0 and max(n.t + n.dur for n in pickup) == first.long
            and pickup == [n for n in last.notes.get(part, []) if n.t >= start])


def _once(bars: list[Bar]) -> list[int]:
    """Its bars without any repeat, each time with the last ending."""
    return [i for i, b in enumerate(bars) if not b.ending or b.last_ending]


# Who has the melody

def _leads(name: str, sung: bool, bars: list[Bar], i: int) -> float:
    """How likely a part has it."""
    line = [n for b in bars for n in _voice(b.notes.get(i, []))]
    there = sum(bool(b.notes.get(i)) for b in bars) / len(bars)
    high = sum(n.midi for n in line) / len(line)
    return high + 40 * sung + 20 * bool(LEADS.search(name)) - 30 * bool(LOW.search(name)) - 40 * (1 - there) + 6 * (i == 0)


def _voice(notes: list[Sound]) -> list[Sound]:
    """A part's melody in one bar: its first voice's, the highest of notes that begin together, each until the next one."""
    if not notes:
        return []
    first = min(n.voice for n in notes)
    top: dict[Fraction, Sound] = {}
    for n in notes:
        if n.voice == first and (n.t not in top or n.midi > top[n.t].midi):
            top[n.t] = n
    line = [top[t] for t in sorted(top)]
    return [replace(n, dur=min(n.dur, then.t - n.t), goes_on=n.goes_on and n.t + n.dur <= then.t) if then else n for n, then in zip(line, [*line[1:], None])]


# As a tune

@dataclass
class Metre:
    said: str
    unit: Fraction  # quarters to a beat
    size: int  # beats in a bar of the score's: 2 (two make one here), or 3, 4, 5 or 7 (one here, or more)
    bar: int  # beats in a bar here
    k: int  # 2: felt in two, two bars laid in one of the synth's
    bpm: float
    swing: float = 0.0


def _metre(time: tuple[int, int], tempo: float | None) -> Metre:
    """How a time signature is counted here, at that many quarters a minute."""
    beats, kind = time
    said, quarter = f"{beats}/{kind}", Fraction(4, kind)
    if beats in (6, 9, 12) and kind >= 8:  # beats of three
        dotted, size = 3 * quarter, beats // 3
        bpm = tempo / float(dotted) if tempo else 112 if beats < 12 else 70
        if bpm < 50:  # so slow that each of the three is a beat
            return Metre(said, quarter, 3, 3, 1, 3 * bpm)
        if said == "6/8":
            # The jig accompaniment already plays the three eighths. Swing here means a written lilt.
            return Metre(said, dotted, size, 4, 2 if bpm >= 100 else 1, bpm)
        # what an accompaniment has between the beats comes as late as the last of the three
        return Metre(said, dotted, size, 3, 1, bpm, 1.0) if size == 3 else Metre(said, dotted, size, 4, 2 if bpm >= 100 else 1, bpm, 1.0 if bpm >= 100 else 0.0)
    if beats in (6, 9, 12) and kind < 8:  # two bars of three, or more
        beats = 3
    if (beats, kind) == (2, 2) or (beats, kind) == (8, 8):  # in cut time a quarter is still what a beat is here
        quarter, beats, tempo = Fraction(1), 4, tempo or (200 if kind == 2 else None)
    if (beats, kind) in ((5, 4), (7, 4)):
        return Metre(said, quarter, beats, beats, 1, tempo or 130)
    if beats not in (2, 3, 4):
        raise Invalid(f"this score is in {said}. What can be played so far is in 2, 3 or 4, in 5/4 or 7/4, or in 6/8, 9/8 or 12/8")
    bpm = tempo / float(quarter) if tempo else 130 if beats == 3 else 110
    return Metre(said, quarter, beats, 3 if beats == 3 else 4, 2 if beats != 3 and bpm > 150 else 1, bpm)


class _Tune:
    """A score's bars laid out one after another, in beats."""

    def __init__(self, bars: list[Bar], order: list[int], whose: int):
        self.whose, self.unfinished = whose, False
        long = lambda i: bars[i].long or Fraction(4 * bars[i].time[0], bars[i].time[1])
        times = Counter()
        for i in order:
            times[bars[i].time] += long(i)
        time = times.most_common(1)[0][0]
        self.metre = m = _metre(time, next((bars[i].tempo for i in order if bars[i].tempo), None))
        swing = next((bars[i].swing for i in order if bars[i].swing is not None), None)
        if swing is not None:
            m.swing = swing
        self.keys = Counter()
        self.lead, self.at, starts = Fraction(0), [], []  # how long the pickup is; on which beat each bar begins; and each section
        total, filled = Fraction(0), Fraction(m.size)
        for p, i in enumerate(order):
            b, before = bars[i], bars[order[p - 1]] if p else None
            beats = long(i) / m.unit
            if not p and beats < m.size and len(order) > 1:
                self.lead = beats
                self.at.append(-beats)
                continue
            if beats < m.size and filled + beats <= m.size:  # the rest of a bar that a repeat sign has cut in two
                self.at.append(total - m.size + filled)
                filled += beats
            else:
                self.at.append(total)
                n = max(1, math.ceil(beats / m.size))
                total, filled = total + n * m.size, beats - (n - 1) * m.size
            new = p == 0 or b.forward or b.begins or before.ends or before.backward or before.back or i <= order[p - 1]
            if new and not (b.ending and i > order[p - 1]):
                starts.append(self.at[-1])
            if self.whose in b.keys:
                self.keys[b.keys[self.whose]] += beats
        self.beats = math.ceil(total / m.bar) * m.bar
        self.lines = {p: self._sounding(bars, order, p) for p in {p for i in order for p in bars[i].notes}}
        self.melody = self._sounding(bars, order, whose, _voice)
        self.chords = self._chords(bars, order)
        self._trim()
        self.starts = [int(s - self.off) // m.bar for s in starts if s >= self.off and (s - self.off) % m.bar == 0]
        self.bars = self.beats // m.bar

    def _sounding(self, bars, order, part, choose=lambda notes: notes) -> list[list]:
        """A part's notes, [when, how long, MIDI number], those that are tied as one."""
        out, tied = [], {}
        for at, i in zip(self.at, order):
            for n in sorted(choose(bars[i].notes.get(part, [])), key=lambda n: n.t):
                t, dur = at + n.t / self.metre.unit, n.dur / self.metre.unit
                had = tied.pop(n.midi, None)
                if had and not n.begins and abs(had[0] + had[1] - t) < Fraction(1, 64):
                    had[1] += dur
                else:
                    had = [t, dur, n.midi]
                    out.append(had)
                if n.goes_on:
                    tied[n.midi] = had
        return out

    def _chords(self, bars, order) -> list[tuple]:
        """The symbols of the part that has the most, each on a beat or half way to the next."""
        has = Counter(p for i in order for p, them in bars[i].chords.items() for _ in them)
        if not has:
            return []
        whose = max(has, key=lambda p: (has[p], -p))
        out = {}
        for at, i in zip(self.at, order):
            for t, root, kind, bass in sorted(bars[i].chords.get(whose, []), key=lambda c: c[0]):
                out[Fraction(round(2 * (at + t / self.metre.unit)), 2)] = (root, kind, bass)
        return sorted(out.items())

    def _trim(self) -> None:
        """Without the bars before the melody begins and after it has ended: a loop goes round."""
        if not self.melody:
            raise Invalid("this part has no notes")
        bar = self.metre.bar
        first = 0 if self.lead and self.melody[0][0] < 0 else max(0, math.floor(self.melody[0][0] / bar))
        last = max(first + 1, min(self.beats // bar, math.ceil(max(n[0] + n[1] for n in self.melody) / bar)))
        self.off, self.beats = first * bar, (last - first) * bar
        for line in (self.melody, *(x for x in self.lines.values())):
            for n in line:
                n[0] -= self.off
        self.chords = [(t - self.off, c) for t, c in self.chords]
        if self.off:
            self.lead = Fraction(0)

    def cut(self, bars: int) -> int:
        """Only its beginning, up to where a section ends if one does. Gives the bar."""
        ends = [s for s in self.starts if bars // 2 <= s <= bars]
        self.bars, self.unfinished = max(ends, default=bars), True
        self.beats = self.bars * self.metre.bar
        self.starts = [s for s in self.starts if s < self.bars]
        return self.bars

    def made(self, name: str, credit: str, lead: str | None) -> tuple[tunes.Tune, dict]:
        m = self.metre
        notes = [n for n in self.melody if n[0] < self.beats]
        ends = [*(n[0] for n in notes[1:]), Fraction(self.beats)]
        notes = [(float(t), float(min(d, then - t)), midi) for (t, d, midi), then in zip(notes, ends) if min(d, then - t) >= Fraction(1, 32)]
        if len(notes) < 2 or notes[-1][0] < 0:
            raise Invalid("this part has no melody: there is only one note")
        parts = _sections(self.starts, self.bars)
        key, scale = self._key([n for n in notes if n[0] >= 0])
        chords, found = self._chart(key, scale, notes), not self.chords
        if m.k == 2 and self.bars % 2 and self.bars * 2 > MOST_BARS:  # no room for two whole passes
            chords[-1]["beats"] += m.bar
            parts = (*parts[:-1], parts[-1] + 1)
        tune = tunes.score(name=name, key=key, scale=scale, metre=m.bar, k=m.k, bpm=m.bpm / m.k, swing=m.swing,
                           parts=parts, notes=[breaks.Note(round(t, 6), round(d, 6), midi) for t, d, midi in notes],
                           chart=chords, credit=credit, lead=lead, jig=m.said == "6/8" and m.size == 2)
        return tune, {"bars": self.bars, "metre": m.said, "chords": "found" if found else "score"}

    def _key(self, notes: list[tuple]) -> tuple[str, str]:
        """Its home note and scale. A signature stands for major or minor, or for a mode: how the tune ends says which."""
        (fifths, mode), = [k for k, _ in self.keys.most_common(1)] or [(0, None)]
        major = 7 * fifths % 12
        if mode in MODES and mode not in ("major", "ionian"):
            return music.KEYS[(major + MODES[mode]) % 12], {"aeolian": "minor"}.get(mode, mode)
        roots = [root for _, (root, _, _) in self.chords]
        long = Counter()
        for _, d, midi in notes:
            long[midi % 12] += d
        first = next((midi for t, _, midi in notes if t % self.metre.bar < EPS), notes[0][2])
        others = [n for line in self.lines.values() for n in line if 0 <= n[0] < self.beats]
        under = lambda at: min((n[2] for n in others if n[0] <= at < n[0] + n[1]), default=None)  # the lowest note there
        down, floor = under(max((n[0] for n in others), default=0)), under(min((n[0] for n in others), default=0))
        end = notes[-1][2]

        def fits(scale: str) -> float:
            home = (major + MODES[scale]) % 12
            third = 3 if scale in ("minor", "dorian") else 4
            own = sum(long[(home + x) % 12] for x in (0, third, 7)) / sum(long.values())
            if scale == "minor":  # the half step under home, which the signature does not have
                own += min(0.75, 10 * long[(home + 11) % 12] / sum(long.values()))
            closes = 0 if self.unfinished else 2.0 * (end % 12 == home) + 2.0 * (down is not None and down % 12 == home)
            opens = 0.5 * (first % 12 == home) + (1.5 if self.unfinished else 0.5) * (floor is not None and floor % 12 == home)
            return (LIKELY[scale] + 0.5 * (mode is not None and scale == "major") + closes + opens + 2 * own
                    + (2.5 * (roots[-1] == home) + 1.0 * (roots[0] == home) + 2 * roots.count(home) / len(roots) if roots else 0))
        scale = max(LIKELY, key=fits)
        return music.KEYS[(major + MODES[scale]) % 12], scale

    def _chart(self, key: str, scale: str, notes: list[tuple]) -> list[dict]:
        """Its chords, one after another, from the first beat to the last."""
        slots, home = music.preset_slots(scale), music.KEYS.index(key)
        its = [(max(t, Fraction(0)), c) for t, c in self.chords if t < self.beats]
        if its:
            its = [(Fraction(0), max((x for x in its if x[0] <= 0), key=lambda x: x[0], default=its[0])[1]), *(x for x in its if x[0] > 0)]
            its = [(t, _item(root, kind, home, key, slots), bass) for t, (root, kind, bass) in its]
        else:
            all_ = [breaks.Note(float(t), float(d), midi) for line in self.lines.values() for t, d, midi in line if 0 <= t < self.beats and d > 0]
            whole = breaks.Tune(home, self.bars, self.metre.bar, (self.bars,), all_ or [breaks.Note(*n) for n in notes])
            its = [(Fraction(t), _item(pcs[0], "min" if (pcs[1] - pcs[0]) % 12 == 3 else "maj", home, key, slots), None)
                   for t, _, pcs in harmonise.chords(whole, slots, [self.metre.bar * b for b in range(self.bars + 1)])]
        out = []
        for (t, item, bass), then in zip(its, [*(x[0] for x in its[1:]), Fraction(self.beats)]):
            if not self.chords and out and out[-1]["chord"] == item:
                out[-1]["beats"] += float(then - t)
            elif then > t:
                entry = {"chord": item, "beats": float(then - t)}
                if bass is not None:
                    entry["bass"] = (bass - home) % 12
                out.append(entry)
        return out


def _item(root: int, kind: str | None, home: int, key: str, slots):
    """A chord as a chart has it. `kind` None: whichever the scale has there."""
    slot = (root - home) % 12
    if kind is None:
        kind = "min" if (slot + 3) % 12 in slots and (slot + 4) % 12 not in slots else "maj"
    if kind in PLAIN:
        return harmony.chord_item(music.KEYS[root] + PLAIN[kind], key, slots)
    return harmony.any_chord(slot, kind)


def _sections(starts: list[int], bars: int) -> tuple[int, ...]:
    """How many bars each part has: from where one begins to the next, none shorter than four. A long one is taken for several, of eight each."""
    cuts = [0]
    for s in sorted(set(starts)):
        if s - cuts[-1] >= 4 and bars - s >= 4:
            cuts.append(s)
    if len(cuts) == 1 and bars == 2 * SECTION:
        return SECTION, SECTION
    out = []
    for size in (b - a for a, b in zip(cuts, [*cuts[1:], bars])):
        many = size // SECTION if size >= 3 * SECTION else 1
        out += [SECTION] * (many - 1) + [size - SECTION * (many - 1)]
    return tuple(out)


# Whose it is

def _named(root, file: str) -> tuple[str, str]:
    """What it is called, and who made it."""
    words = lambda x: " ".join((x or "").split())
    name = words(root.findtext("work/work-title")) or words(root.findtext("movement-title"))
    if not name or re.fullmatch(r"(untitled|title|score|new score|partitur)( score)?\d*", name, re.I) or name.lower().endswith((".mscz", ".mscx", ".xml", ".musicxml", ".mxl", ".sib", ".mus")):
        large = [(float(_number(w.get("font-size"), 0)), words(w.text)) for w in root.findall("credit/credit-words") if words(w.text)]
        name = PurePath(file.replace("\\", "/")).stem.replace("_", " ").strip() or max(large, default=(0, ""))[1] or "A tune of yours"
    who = {}
    for c in root.findall("identification/creator"):
        its, does = words(c.text), c.get("type", "composer")
        if m := re.match(r"(?:arr\.?|arranged)( by)?[: ]+(?=\w)", its, re.I):
            its, does = its[m.end():], "arranger"
        its = re.sub(r"^(composed|music|words and music|written) by:? ", "", its, flags=re.I)
        if its and its.lower() not in ("composer", "composer / arranger", "arranger", "lyricist", "unknown", "anonymous", "anon."):
            who.setdefault(does, its[:80])
    if re.match(r"trad", who.get("composer", ""), re.I):
        made = ["Traditional"]
        who.pop("composer")
    else:
        made = []
    made += [f"{does} {who[t]}" for t, does in (("composer", "composed by"), ("arranger", "arranged by")) if t in who]
    credit = ", ".join(made)
    return name[:60].strip(), f"{credit[0].upper()}{credit[1:]}; from a score of yours" if credit else "From a score of yours"


def _told_apart(names: list[str]) -> list[str]:
    """Each part by a name of its own."""
    many = Counter(names)
    return [f"{n} {names[:i + 1].count(n)}" if many[n] > 1 else n for i, n in enumerate(names)]
