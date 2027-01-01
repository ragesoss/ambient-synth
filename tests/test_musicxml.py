"""Scores that somebody brings (ambient/musicxml.py): what is in them, and what they become."""

import base64
import io
import json
import random
import zipfile
from urllib.parse import quote

import pytest

from ambient import genres, musicxml, tunes
from ambient.app import App
from ambient.state import Invalid, whole

from playing import run  # noqa: F401  (the tests' folder is on the path)


def note(name: str, dur: int, *, chord=False, tie="", voice=1, staff=None, more="") -> str:
    """"C4", "F#5", "Bb3" or "r", in divisions."""
    if name == "r":
        pitch = "<rest/>"
    else:
        alter = {"#": 1, "b": -1}.get(name[1:-1], 0)
        pitch = f"<pitch><step>{name[0]}</step>{f'<alter>{alter}</alter>' if alter else ''}<octave>{name[-1]}</octave></pitch>"
    ties = "".join(f'<tie type="{t}"/>' for t in tie.split())
    return (f"<note>{'<chord/>' if chord else ''}{pitch}<duration>{dur}</duration>{ties}<voice>{voice}</voice>"
            f"{f'<staff>{staff}</staff>' if staff else ''}{more}</note>")


def chord(root: str, kind="major", alter=0, more="") -> str:
    return f"<harmony><root><root-step>{root}</root-step>{f'<root-alter>{alter}</root-alter>' if alter else ''}</root><kind>{kind}</kind>{more}</harmony>"


def head(time="4/4", fifths=0, mode="", divisions=2, more="") -> str:
    beats, kind = time.split("/")
    return (f"<attributes><divisions>{divisions}</divisions><key><fifths>{fifths}</fifths>{f'<mode>{mode}</mode>' if mode else ''}</key>"
            f"<time><beats>{beats}</beats><beat-type>{kind}</beat-type></time>{more}</attributes>")


def line(names: str, dur: int) -> str:
    return "".join(note(n, dur) for n in names.split())


def score(*parts, title="A Test", names=(), extra="") -> bytes:
    """Each part a list of bars; a bar is what is in it, or (its attributes, that)."""
    ids = [f"P{i}" for i in range(len(parts))]
    listed = "".join(f'<score-part id="{p}"><part-name>{names[i] if i < len(names) else p}</part-name></score-part>' for i, p in enumerate(ids))
    bars = lambda part: "".join(f'<measure number="{i}"{b[0] if isinstance(b, tuple) else ""}>{b[1] if isinstance(b, tuple) else b}</measure>' for i, b in enumerate(part, 1))
    return (f'<?xml version="1.0" encoding="UTF-8"?><!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 4.0 Partwise//EN" "http://www.musicxml.org/dtds/partwise.dtd">'
            f'<score-partwise version="4.0"><work><work-title>{title}</work-title></work>{extra}<part-list>{listed}</part-list>'
            + "".join(f'<part id="{p}">{bars(part)}</part>' for p, part in zip(ids, parts)) + "</score-partwise>").encode()


AGAIN, BEGIN = '<barline location="right"><repeat direction="backward"/></barline>', '<barline location="left"><repeat direction="forward"/></barline>'
FOUR = ["C4 E4 G4 E4", "F4 A4 C5 A4", "G4 B4 D5 B4", "C5 G4 E4 C4"]


def simple(n=4, time="4/4", **kw) -> list[str]:
    return [(head(time, **kw) if not i else "") + line(FOUR[i % 4], 2) for i in range(n)]


def said(b) -> list[tuple]:
    return [(n.t, n.dur, n.midi) for n in b.tune.melody.notes]


def chart(b) -> list[tuple]:
    return [(e["chord"], e["beats"]) for e in b.tune.loop]


def ending(numbers: str, kind: str, repeat=False) -> str:
    where = "left" if kind == "start" else "right"
    return f'<barline location="{where}"><ending number="{numbers}" type="{kind}"/>{"<repeat direction=%sbackward%s/>" % (chr(34), chr(34)) if repeat else ""}</barline>'


# what is in it

def test_a_melody_with_its_chords():
    bars = simple()
    bars = [chord(r, k) + b if i else b.replace("</attributes>", "</attributes>" + chord(r, k)) for i, (b, (r, k)) in enumerate(zip(bars, (("C", "major"), ("F", "major-seventh"), ("G", "dominant"), ("C", "major"))))]
    b = musicxml.read(score(bars, title="My Tune", extra='<identification><creator type="composer">Ada Example</creator></identification>'))
    t = b.tune
    assert (t.name, t.key, t.scale, t.metre, t.k, t.melody.bars) == ("My Tune", "C", "major", 4, 1, 4)
    assert t.credit == "Composed by Ada Example; from a score of yours" and t.terms is None
    assert said(b)[:5] == [(0, 1, 60), (1, 1, 64), (2, 1, 67), (3, 1, 64), (4, 1, 65)]
    assert chart(b) == [(1, 4), ("IVmaj7", 4), ("V7", 4), (1, 4)]
    assert b.says == {"bars": 4, "metre": "4/4", "chords": "score", "left_out": []}


def test_both_readers_give_the_same_score_including_swing_restrikes_and_a_written_bass(tmp_path):
    swing = '<direction><sound tempo="170"><swing><first>5</first><second>3</second><swing-type>eighth</swing-type></swing></sound></direction>'
    bass = '<bass><bass-step>C</bass-step></bass>'
    bars = [head() + swing + chord("C") + line(FOUR[0], 2), chord("C") + line(FOUR[1], 2),
            chord("G") + note("G4", 2) + chord("G", more=bass) + line("B4 D5 B4", 2),
            chord("C") + line(FOUR[3], 2) + AGAIN]
    xml = musicxml.read(score(bars, names=("Banjo",))).tune
    path = tmp_path / "tune.json"
    path.write_text(json.dumps({
        "name": "A Test", "key": "C", "scale": "major", "metre": 4, "in_two": True, "bpm": 85, "swing": 0.75,
        "lead": "Banjo", "parts": [4], "chart": ["| C | C | G G/C / / | C |"], "credit": xml.credit, "pickup": [],
        "melody": [[i, 1, p] for i, p in enumerate([60, 64, 67, 64, 65, 69, 72, 69, 67, 71, 74, 71, 72, 67, 64, 60])]}))
    assert xml == tunes._read(path)
    assert xml.loop[3]["bass"] == 0 and xml.melody.bars == 4


def test_slash_bass_transposes_with_its_part():
    bass = '<bass><bass-step>B</bass-step><bass-alter>-1</bass-alter></bass>'
    trans = '<transpose><chromatic>-2</chromatic></transpose>'
    b = musicxml.read(score([head(fifths=2, more=trans) + chord("D", more=bass) + line("D4 F#4 A4 D4", 2)]))
    assert b.tune.key == "C" and b.tune.loop[0]["chord"] == 1 and b.tune.loop[0]["bass"] == 8


def test_a_melody_without_chords_is_given_some():
    b = musicxml.read(score(simple()))
    assert b.says["chords"] == "found" and chart(b)[0][0] == 1 and sum(n for _, n in chart(b)) == 16
    assert {c for c, _ in chart(b)} >= {1, 4, 5}


def test_ties_rests_grace_notes_and_chords_of_notes():
    bar = (head() + note("C4", 2, tie="start") + note("C4", 2, tie="stop start") + "<note><grace/><pitch><step>B</step><octave>4</octave></pitch><voice>1</voice></note>"
           + note("r", 2) + note("E4", 2) + note("G4", 2, chord=True))
    b = musicxml.read(score([bar, note("C4", 4, tie="stop") + note("D4", 4)]))
    assert said(b) == [(0, 2, 60), (3, 1, 67), (4, 2, 60), (6, 2, 62)]  # not tied over the rest: it is another note
    b = musicxml.read(score([head() + note("D4", 6) + note("C4", 2, tie="start"), note("C4", 4, tie="stop") + note("D4", 4)]))
    assert said(b) == [(0, 3, 62), (3, 3, 60), (6, 2, 62)]


def test_the_upper_voice_of_a_piano():
    """Not the other voice, nor the left hand; and in a bar where the first voice rests, the next one."""
    left = "<backup><duration>8</duration></backup>" + note("C3", 8, voice=5, staff=2)
    second = "<backup><duration>8</duration></backup>" + note("E4", 8, voice=2, staff=1)
    bars = [head(more="<staves>2</staves>") + "".join(note(n, 2, voice=1, staff=1) for n in FOUR[0].split()) + second + left, second.replace("<backup><duration>8</duration></backup>", "", 1) + left]
    assert said(musicxml.read(score(bars))) == [(0, 1, 60), (1, 1, 64), (2, 1, 67), (3, 1, 64), (4, 4, 64)]


def test_who_has_the_melody():
    low = [(head() if not i else "") + line("C3 G2 C3 G2", 2) for i in range(4)]
    b = musicxml.read(score(low, simple(), names=("Bass", "Flute")))
    assert b.parts == ["Bass", "Flute"] and b.part == 1 and said(b)[0][2] == 60
    b = musicxml.read(score(low, simple(), names=("Bass", "Flute")), part=0)
    assert b.part == 0 and said(b)[0][2] == 48
    assert musicxml.read(score(simple(), simple(), names=("Violin", "Violin"))).parts == ["Violin 1", "Violin 2"]
    sung = [b.replace("</note>", "<lyric><text>la</text></lyric></note>") for b in low]
    assert musicxml.read(score(simple(), sung, names=("Piano", "Tenor"))).part == 1
    with pytest.raises(Invalid):
        musicxml.read(score(simple()), part=3)


def test_an_instrument_that_sounds_otherwise_than_it_is_written():
    """A clarinet in B flat: written in D, it sounds in C."""
    up = "<transpose><diatonic>-1</diatonic><chromatic>-2</chromatic></transpose>"
    bars = [head(fifths=2, more=up) + chord("D") + line("D4 F#4 A4 F#4", 2), line("G4 B4 D5 B4", 2), line("A4 C#5 E5 C#5", 2), line("D5 A4 F#4 D4", 2)]
    b = musicxml.read(score(bars))
    assert (b.tune.key, said(b)[0][2], chart(b)[0][0]) == ("C", 60, 1)


# how it goes

@pytest.mark.parametrize("bars, order", [
    ("x x: x x", [0, 1, 0, 1, 2, 3]),
    ("x :x x: x", [0, 1, 2, 1, 2, 3]),
    ("x 1x: 2x x", [0, 1, 0, 2, 3]),
    ("x 1x 1x: 2x x", [0, 1, 2, 0, 3, 4]),
    ("x 12x: 3x", [0, 1, 0, 1, 0, 2]),
    ("x :x 1x: x", [0, 1, 2, 1, 3]),
    ("x :x 1x: x x:", [0, 1, 2, 1, 3, 4, 3, 4]),
    ("x xF x xC", [0, 1, 2, 3, 0, 1]),
    ("x xS xT xD xO x", [0, 1, 2, 3, 1, 2, 4, 5]),
    ("x 1x: 2x xF xC", [0, 1, 0, 2, 3, 4, 0, 2, 3]),
    ("x x: x x:", [0, 1, 0, 1, 2, 3, 2, 3]),
])
def test_repeats_endings_and_da_capo(bars, order):
    out = []
    for i, x in enumerate(bars.split()):
        b = head() if not i else ""
        nums = "".join(c for c in x if c.isdigit())
        nxt = bars.split()[i + 1] if i + 1 < len(bars.split()) else ""
        before = bars.split()[i - 1] if i else ""
        b += BEGIN if x.startswith(":") else ""
        b += ending(",".join(nums), "start") if nums and not (before.strip(":")[:-1] == nums and not before.endswith(":")) else ""
        b += "<direction><direction-type><segno/></direction-type></direction>" if "S" in x else ""
        b += "<direction><direction-type><coda/></direction-type></direction>" if "O" in x else ""
        b += note(f"{'CDEFGAB'[i]}4", 8)
        b += "<direction><direction-type><words>Fine</words></direction-type></direction>" if "F" in x else ""
        b += "<direction><direction-type><words>To Coda</words></direction-type></direction>" if "T" in x else ""
        b += "<direction><direction-type><words>D.C. al Fine</words></direction-type></direction>" if "C" in x else ""
        b += '<direction><direction-type><words>D.S. al Coda</words></direction-type><sound dalsegno="x"/></direction>' if "D" in x else ""
        ends = nums and not (nxt.strip(":").startswith(nums) and not x.endswith(":"))
        b += ending(",".join(nums), "stop", x.endswith(":")) if ends else AGAIN if x.endswith(":") else ""
        out.append(b)
    white = [0, 2, 4, 5, 7, 9, 11]
    assert [white.index(m - 60) for _, _, m in said(musicxml.read(score(out)))] == order


def test_parts_are_from_repeats_and_double_bars():
    bars = simple(16)
    bars[7] += AGAIN
    bars[8] = BEGIN + bars[8]
    bars[15] += AGAIN
    b = musicxml.read(score(bars))
    assert b.tune.melody.parts == (8, 8, 8, 8) and b.tune.melody.letters() == ["A", "A", "A", "A"]
    bars = simple(12)
    bars[3] += '<barline location="right"><bar-style>light-light</bar-style></barline>'
    assert musicxml.read(score(bars)).tune.melody.parts == (4, 8)
    assert musicxml.read(score(simple(32))).tune.melody.parts == (8, 8, 8, 8)


def test_a_pickup_leads_into_the_next_time():
    bars = [(' implicit="yes"', head() + note("G4", 2)), *(line(x, 2) for x in FOUR[:3]), line("C5 G4 E4", 2)]
    b = musicxml.read(score(bars))
    assert b.tune.melody.bars == 4 and said(b)[0] == (0, 1, 60) and said(b)[-1] == (15, 1, 67)
    bars[-1] = note("C5", 8)  # a last bar that leaves no room gives way
    assert said(musicxml.read(score(bars)))[-2:] == [(12, 3, 72), (15, 1, 67)]


def test_padded_pickup_already_at_the_end_of_the_repeat():
    marks = '<sound tempo="180"><swing><first>5</first><second>3</second></swing></sound>'
    lead = line("G4 A4 B4", 1)
    first = head() + marks + note("r", 5) + lead
    body = [BEGIN + chord("C") + line(FOUR[0], 2), chord("F") + line(FOUR[1], 2),
            chord("G") + line(FOUR[2], 2), chord("C") + note("C5", 4) + note("r", 1) + lead + AGAIN]
    b = musicxml.read(score([first, *body]))
    assert b.says["bars"] == 4 and b.tune.melody.parts == (4,)
    assert (b.tune.k, b.tune.tempo, b.tune.swing) == (2, .4, .75)
    assert said(b)[0] == (0, 1, 60) and said(b)[-3:] == [(14.5, .5, 67), (15, .5, 69), (15.5, .5, 71)]
    # A different lead-in or an opening chord is material outside the repeat.
    for intro in (first.replace(lead, line("F4 A4 B4", 1)), head() + marks + chord("G") + note("r", 5) + lead):
        assert musicxml.read(score([intro, *body])).says["bars"] == 9


def test_a_bar_that_a_repeat_has_cut_in_two_is_one():
    bars = [(' implicit="yes"', head() + note("G4", 2)), line(FOUR[0], 2), line("C5 G4 E4", 2) + AGAIN, (' implicit="yes"', BEGIN + note("A4", 2)), line(FOUR[1], 2), line("C5 G4 E4", 2) + AGAIN]
    b = musicxml.read(score(bars))
    assert b.tune.melody.bars == 8 and all(n.t % 1 == 0 for n in b.tune.melody.notes)
    assert [m for t, _, m in said(b) if t % 4 == 3] == [64, 67, 64, 69, 69, 69, 69, 67]  # the pickup's note at the end of each time through


# its metre

@pytest.mark.parametrize("time, tempo, bar, k, bpm, first", [
    ("4/4", 120, 4, 1, 120, [0, 1]), ("3/4", 140, 3, 1, 140, [0, 1]), ("2/4", 100, 4, 1, 100, [0, 1]), ("2/2", None, 4, 2, 100, [0, 1]),
    ("4/4", 200, 4, 2, 100, [0, 1]), ("6/8", 165, 4, 2, 55, [0, 2 / 3]), ("6/8", 105, 4, 1, 70, [0, 2 / 3]), ("6/8", 60, 3, 1, 120, [0, 2]),
    ("5/4", 140, 5, 1, 140, [0, 1]), ("7/4", None, 7, 1, 130, [0, 1]), ("9/8", 165, 3, 1, 110, [0, 2 / 3]), ("12/8", 105, 4, 1, 70, [0, 2 / 3]), ("3/8", 60, 3, 1, 120, [0, 2]), ("3/2", 180, 3, 1, 90, [0, 0.5]), ("6/4", 120, 3, 1, 120, [0, 1])])
def test_metres(time, tempo, bar, k, bpm, first):
    beats, kind = map(int, time.split("/"))
    quarters = beats * 4 // kind if beats * 4 % kind == 0 else beats * 4 / kind
    bars = [(head(time) + (f'<sound tempo="{tempo}"/>' if tempo else "") if not i else "") + "".join(note("CDEFGAB"[(i + j) % 7] + "4", 2) for j in range(int(quarters)))
            + (note("G4", 1) if quarters % 1 else "") for i in range(8)]
    t = musicxml.read(score(bars)).tune
    assert (t.metre, t.k, round(50 + 100 * t.tempo)) == (bar, k, bpm)
    assert t.jig == (time == "6/8" and bar == 4)
    if t.jig:
        assert t.swing == 0  # three written eighths already fill the beat
    assert [round(n.t, 5) for n in t.melody.notes[:2]] == [round(x, 5) for x in first]
    assert sum(e["beats"] for e in t.loop) * t.k == pytest.approx(t.melody.beats)


def test_a_bar_that_is_shorter_than_the_others_waits_and_a_tune_in_seven_eighths_is_refused():
    bars = simple(3)
    bars[1] = "<attributes><time><beats>2</beats><beat-type>4</beat-type></time></attributes>" + line("F4 A4", 2)
    bars[2] = "<attributes><time><beats>4</beats><beat-type>4</beat-type></time></attributes>" + line(FOUR[2], 2)
    assert [t for t, *_ in said(musicxml.read(score(bars)))] == [0, 1, 2, 3, 4, 5, 8, 9, 10, 11]
    with pytest.raises(Invalid, match="7/8"):
        musicxml.read(score([head("7/8") + line("C4 D4 E4 F4 G4 A4 B4", 1)] * 4))


# its key

@pytest.mark.parametrize("fifths, mode, bars, key", [
    (0, "", FOUR, ("C", "major")),
    (0, "", ["A4 C5 E5 C5", "D5 F5 A5 F5", "E5 G#5 B5 G#5", "A5 E5 C5 A4"], ("A", "minor")),
    (0, "major", ["A4 C5 E5 C5", "D5 F5 A5 F5", "E5 G#5 B5 G#5", "A5 E5 C5 A4"], ("A", "minor")),  # some programs say major whatever it is
    (0, "", ["D4 F4 A4 F4", "C4 E4 G4 E4", "D4 F4 A4 B4", "A4 F4 E4 D4"], ("D", "dorian")),
    (0, "dorian", FOUR, ("D", "dorian")),
    (-3, "minor", ["C4 Eb4 G4 Eb4"] * 4, ("C", "minor")),
    (6, "", ["F#4 A#4 C#5 A#4", "B4 D#5 F#5 D#5", "C#5 F5 G#5 F5", "F#5 C#5 A#4 F#4"], ("F#", "major"))])
def test_its_key(fifths, mode, bars, key):
    t = musicxml.read(score([(head(fifths=fifths, mode=mode) if not i else "") + line(b, 2) for i, b in enumerate(bars)])).tune
    assert (t.key, t.scale) == key


def test_the_bass_says_where_home_is():
    """A melody that ends on the third or the fifth: major and minor of one signature are told apart by what is under it."""
    top = ["E4 A4 C5 A4", "F4 A4 C5 A4", "E4 G4 B4 G4", "A4 E4 C4 E4"]
    under = lambda names: [(head() if not i else "") + note(n, 8) for i, n in enumerate(names.split())]
    upper = [(head() if not i else "") + line(b, 2) for i, b in enumerate(top)]
    assert musicxml.read(score(upper, under("C3 F2 E2 A2"), names=("Flute", "Bass"))).tune.scale == "minor"
    assert musicxml.read(score(upper, under("A2 F2 G2 C3"), names=("Flute", "Bass"))).tune.scale == "major"


# the file

def test_zipped_and_bar_by_bar():
    plain = score(simple())
    zipped = io.BytesIO()
    with zipfile.ZipFile(zipped, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("META-INF/container.xml", '<container><rootfiles><rootfile full-path="my score.xml"/></rootfiles></container>')
        z.writestr("other.xml", "<x/>")
        z.writestr("my score.xml", plain)
    assert said(musicxml.read(zipped.getvalue())) == said(musicxml.read(plain))
    bars = simple()
    timewise = ('<score-timewise><part-list><score-part id="P0"><part-name>P</part-name></score-part></part-list>'
                + "".join(f'<measure number="{i}"><part id="P0">{b}</part></measure>' for i, b in enumerate(bars)) + "</score-timewise>").encode()
    assert said(musicxml.read(timewise)) == said(musicxml.read(plain))
    assert said(musicxml.read(plain.decode().replace("UTF-8", "UTF-16").encode("utf-16"))) == said(musicxml.read(plain))


@pytest.mark.parametrize("data", [
    b"", b"MThd\0\0\0\x06", b"%PDF-1.4", b"PK\x03\x04 no zip", b"<html><body/></html>", score([head() + note("r", 8)]), score([]), score([head() + note("C4", 8)]),
    b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;">]><score-partwise>&b;</score-partwise>',
    score(simple()).replace(b"<duration>2</duration>", b"<duration>x</duration>"), score(simple())[:900]])
def test_what_is_no_score_is_refused_in_words(data):
    with pytest.raises(Invalid) as e:
        musicxml.read(data)
    assert len(str(e.value)) > 15


def test_a_long_score_is_cut_and_says_so():
    b = musicxml.read(score(simple(300)))
    assert b.tune.melody.bars == musicxml.MOST_BARS and b.says["left_out"] == ["what comes after bar 128"]
    bars = simple(100)
    bars[-1] += AGAIN
    b = musicxml.read(score(bars))
    assert b.tune.melody.bars == 100 and b.says["left_out"] == ["its repeats"]


def test_musescore_s_own_file_is_told_how_to_become_one_that_can_be_read():
    its = io.BytesIO()
    with zipfile.ZipFile(its, "w") as z:
        z.writestr("META-INF/container.xml", '<container><rootfiles><rootfile full-path="tune.mscx"/></rootfiles></container>')
        z.writestr("tune.mscx", "<museScore/>")
    with pytest.raises(Invalid, match="MuseScore's own file.*Export"):
        musicxml.read(its.getvalue(), "tune.mscz")


@pytest.mark.parametrize("seed", range(12))
def test_whatever_is_in_it(seed):
    """Bars that are too long or too short, tuplets, voices at random, signs without their others: a tune, or a refusal."""
    rng = random.Random(seed)
    for _ in range(12):
        bars = []
        for i in range(rng.randrange(1, 24)):
            b = head(rng.choice(("4/4", "3/4", "6/8", "2/4", "7/8")), rng.randrange(-7, 8), divisions=rng.choice((1, 2, 12))) if not i or rng.random() < 0.05 else ""
            for _ in range(rng.randrange(0, 9)):
                b += rng.choice((lambda: note(rng.choice("CDEFGAB") + str(rng.randrange(2, 7)), rng.randrange(1, 25), chord=rng.random() < 0.1, tie=rng.choice(("", "", "start", "stop")), voice=rng.choice((1, 1, 1, 2))),
                                 lambda: note("r", rng.randrange(1, 9)), lambda: f"<backup><duration>{rng.randrange(1, 9)}</duration></backup>",
                                 lambda: chord(rng.choice("CDEFGAB"), rng.choice((*musicxml.KINDS, "none", "power", "Neapolitan")), rng.choice((-1, 0, 1)))))()
            b += rng.choice(("", "", "", "", AGAIN, BEGIN, ending("1", "start"), ending("2", "stop"), "<direction><direction-type><words>D.C.</words></direction-type></direction>"))
            bars.append(b)
        try:
            t = musicxml.read(score(bars)).tune
        except Invalid:
            continue
        assert sum(e["beats"] for e in t.loop) * t.k == pytest.approx(t.melody.beats) and sum(t.melody.parts) == t.melody.bars
        assert all(a.end <= b.t + 1e-4 for a, b in zip(t.melody.notes, t.melody.notes[1:])) and all(0 <= n.t < t.melody.beats and n.dur > 0 for n in t.melody.notes)


# on the page

@pytest.fixture
def page():
    app = App()

    def ask(method, path, **body):
        out = json.loads(app.request(0.0, 0.0, method, path, json.dumps(body) if body else None))
        page.kept = json.dumps(out["keep"]) if "keep" in out else page.kept
        return out
    page = lambda method, path, **body: ask(method, path, **body)
    page.kept = None
    yield page
    for name in list(tunes.OWN):
        tunes.forget(name)


def bring(page, data: bytes, **more) -> dict:
    out = page("POST", "/api/tunes", file="a file.musicxml", data=base64.b64encode(data).decode(), **more)
    assert out["status"] == 200, out["data"]
    return out["data"]


def test_a_score_is_a_tune_in_every_genre_and_evolves(page):
    s = bring(page, score(simple(16), title="Mine, All Mine"))
    name = s["brought"]
    assert name == "Mine, All Mine" and [t["id"] for t in s["own"]] == [name] and s["own"][0]["bars"] == 16
    for in_it in s["own"][0]["in"].values():
        s = page("POST", f"/api/preset/{quote(in_it)}")["data"]
        assert s["explain"]["tune"]["name"] == in_it and s["explain"]["tune"]["all"], in_it
    assert len(s["own"][0]["in"]) == 1 + len(genres.GENRES)
    for _ in range(12):
        assert page("POST", "/api/evolve/now")["status"] == 200


def test_it_is_there_at_the_next_visit(page):
    name = bring(page, score(simple(16)))["brought"]
    before = page("POST", f"/api/preset/{quote(name + ', tango')}")["data"]
    notes, kept = tunes.TUNES[name].melody.notes, page.kept
    tunes.forget(name)
    app = App(kept)
    after = json.loads(app.request(0.0, 0.0, "GET", "/api/status"))["data"]
    assert after["own"] == before["own"] and after["state"] == before["state"] and after["explain"]["tune"] == before["explain"]["tune"]
    assert tunes.TUNES[name].melody.notes == notes
    tunes.forget(name)
    broken = json.loads(kept)
    broken["tunes"] = [{}, None, {**broken["tunes"][0], "notes": []}, {**broken["tunes"][0], "name": "Mode Collapse"}, {**broken["tunes"][0], "key": "H"}]
    assert json.loads(App(json.dumps(broken)).request(0.0, 0.0, "GET", "/api/status"))["data"]["own"] == []


def test_its_name_is_its_own(page):
    """No other tune's or preset's, whatever the score is called; the same score is the same tune."""
    names = [bring(page, score(simple(n), title=t))["brought"] for n, t in ((4, "Mode Collapse"), (4, "Dawn"), (4, "Mode Collapse, tango"), (4, "Air"), (4, "Air"), (5, "Air"))]
    assert names == ["Mode Collapse 2", "Dawn 2", "Mode Collapse, tango 2", "Air", "Air", "Air 2"]
    assert whole("Dawn")["harmony"] != whole("Dawn 2")["harmony"]


def test_another_part_can_have_the_melody_and_it_can_be_removed(page):
    low = [(head() if not i else "") + line("C3 G2 C3 G2", 2) for i in range(4)]
    data = score(simple(), low, names=("Flute", "Bass"))
    first = bring(page, data)["brought"]
    s = bring(page, data, part=1, instead=first)
    assert s["brought"] == first and len(s["own"]) == 1 and s["own"][0]["part"] == 1 and s["own"][0]["parts"] == ["Flute", "Bass"]
    page("POST", f"/api/preset/{quote(first + ', dub')}")
    s = page("DELETE", f"/api/tunes/{quote(first)}")["data"]
    assert s["own"] == [] and s["explain"]["tune"] is None and s["error"] is None
    assert page("POST", f"/api/preset/{quote(first)}")["status"] == 404 and page("DELETE", "/api/tunes/Mode%20Collapse")["status"] == 404
    assert page("POST", "/api/tunes", file="x", data="?")["status"] == 400
    assert page("POST", "/api/tunes", file="x", data=base64.b64encode(b"no").decode())["status"] == 400
