"""Presets for one part of the sound at a time, and combinations of them.

A sound has four parts. Each setting belongs to one:

- Harmony: the scale, the metre, the progression, the harmonic rhythm, the
  chord color.
- Melody: the line's style and shape, how busy it is, its register.
- Beat: the tempo and feel, and the pattern each part in time plays.
- Sound: who plays each part (the voices) and how loud, the atmosphere,
  and the room (space, echo, brightness, motion, drive).

The key, the tuning and the volume belong to none: no preset changes them.
A part preset sets every setting of its part (a setting it does not name
takes the default), so it sounds the same whatever was there before.
A song is a harmony and a melody; a style is a beat and a sound; a mood is
all four, in a key.
"""

from . import acid, ambient, bossa, dance, dub, electronic, genres, gypsy, irish, mathrock, neworleans, tango, technopunk, tunes
from .sounds import OFF
from .tunes import ARRANGED, TUNES

# Keep earlier presets in place for seeded choices.
BANDS = gypsy, tango, dub, bossa, acid, technopunk, neworleans, mathrock, ambient, irish, *dance.STYLES, dance.TECHNO
FIRST = "Mode Collapse"  # the tune that comes first on the page: every genre was made with it
IN_GENRES = {t.name: t for band in BANDS for t in ARRANGED.values() if t.genre == band.NAME}

PARTS = {
    "harmony": ("Harmony", ["tones", "harmony.metre", "harmony.style", "harmony.loop", "harmony.length", "harmony.resolve",
                            "harmony.rhythm", "harmony.size", "harmony.plain", "harmony.borrow"]),
    "melody": ("Melody", ["melody.style", "melody.phrase", "melody.variation", "melody.range", "melody.leaps",
                          "melody.syncopation", "melody.pickups", "melody.pull", "melody.density", "melody.line", "shape.notes",
                          "shape.height"]),
    "beat": ("Beat", ["shape.tempo", "shape.swing", "shape.pump", "beat.drums", "beat.bass", "beat.chords",
                      "beat.pulse"]),
    "sound": ("Sound", ["layers.pad", "layers.bass", "layers.melody", "layers.pulse", "layers.drums",
                        "layers.texture", "shape.space", "shape.echo", "shape.bright", "shape.motion",
                        "shape.drive"]),
}
OUTSIDE = ["key", "adaptive", "volume"]  # in no part


def part_of(path: str) -> str | None:
    for part, (_, paths) in PARTS.items():
        if path in paths:
            return part
    return None


def _h(scale, style="Wander", rhythm=0.25, color=0.7, loop=None, length=0.5, resolve=0.5, plain=False, borrow=0.0,
       metre=4):
    """color: 0 triads, 0.5 sevenths, 1 ninths, or a mix (Chord size 3 to 5)"""
    h = {"metre": metre, "style": style, "rhythm": rhythm, "size": round((3 + 2 * color) / 5, 3), "length": length,
         "resolve": resolve, "plain": plain, "borrow": borrow}
    if loop:
        h["loop"] = loop
    return {"scale": scale, "harmony": h}


def _tune_h(t):
    """A tune's own harmony. In a genre it is in equal temperament, as those instruments are made."""
    return {**_h(t.scale, "Loop", 1.0, 0.0, t.loop, plain=True, metre=t.metre), **({"family": "equal"} if t.genre else {})}


def _m(style="Scattered", notes=0.3, height=0.5, **line):
    return {"melody": {"style": style, **line}, "shape": {"notes": notes, "height": height}}


def _b(tempo, drums=OFF, bass="Held", chords="Held", pulse=OFF, swing=0.0, pump=0.3):
    return {"shape": {"tempo": tempo, "swing": swing, "pump": pump},
            "beat": {"drums": drums, "bass": bass, "chords": chords, "pulse": pulse}}


def _s(pad, bass, melody, texture=(OFF, 0.3), pulse=("Pluck", 0.4), drums=("Electronic", 0.6),
       space=0.6, echo=0.2, bright=0.4, motion=0.3, drive=0.1):
    lay = lambda v: {"voice": v[0], "level": v[1]}
    return {"layers": {"pad": lay(pad), "bass": lay(bass), "melody": lay(melody), "texture": lay(texture),
                       "pulse": lay(pulse), "drums": lay(drums)},
            "shape": {"space": space, "echo": echo, "bright": bright, "motion": motion, "drive": drive}}


# Solventless Hop's own chart a bar to a bar, at the pace of a slow reel: the tune itself is laid in two
HOP = TUNES["Solventless Hop"]
HOP_IN_FOUR = [{**e, "beats": HOP.k * e["beats"]} for e in tunes.unsigned(HOP.loop)]

# Harmonic rhythm: 0 16 bars a chord, 0.25 8, 0.5 4, 0.75 2, 1 one bar.
HARMONY = {
    "Drift": ("Major pentatonic, wandering, a chord every 8 bars", _h("major_pentatonic")),
    "Lydian glow": ("Lydian, wandering slowly: bright and floating", _h("lydian", color=0.6)),
    "Deep": ("Natural minor, wandering very slowly", _h("minor", rhythm=0.0, color=0.75)),
    "Modal": ("Dorian, wandering: minor with a bright sixth", _h("dorian", color=0.75)),
    "Whole tone": ("Whole tone, wandering: dreamy, no home", _h("whole_tone", color=0.6)),
    "Phrygian": ("Phrygian, wandering every 4 bars: dark", _h("phrygian", rhythm=0.5, color=0.6)),
    "Hirajoshi": ("A Japanese pentatonic, very slow", _h("hirajoshi", rhythm=0.0, color=0.5)),
    "Pop": ("Major, I–V–vi–IV, two bars a chord, plain triads", _h("major", "Loop", 0.75, 0.15, [1, 5, 6, 4], plain=True)),
    "Doo-wop": ("Major, I–vi–IV–V, two bars a chord", _h("major", "Loop", 0.75, 0.1, [1, 6, 4, 5], plain=True)),
    "Ballad": ("Major, functional cycles of four that mostly come home", _h("major", "Functional", 0.75, 0.4, resolve=0.6, borrow=0.3)),
    "Minor ballad": ("Natural minor, functional cycles, sevenths", _h("minor", "Functional", 0.75, 0.75, borrow=0.5)),
    "Elegy": ("Natural minor, long cycles of eight that come home", _h("minor", "Functional", 0.75, 0.6, length=0.9, resolve=0.7, borrow=0.5)),
    "Canon": ("Major, Pachelbel's Canon, a chord a bar", _h("major", "Loop", 1.0, 0.25, [1, 5, 6, 3, 4, 1, 4, 5], plain=True)),
    "ii–v–i": ("Dorian, ii–v–i–i with ninths: lo-fi", _h("dorian", "Loop", 0.75, 0.9, [2, 5, 1, 1])),
    "Jazz": ("Major, the turnaround I–VI7–ii–V with ninths (VI7 borrowed: the V of ii)",
             _h("major", "Loop", 0.75, 0.95, [1, "V/ii", 2, 5], borrow=0.4)),
    "Epic minor": ("Natural minor, i–VI–III–VII, four bars a chord", _h("minor", "Loop", 0.5, 0.3, [1, 6, 3, 7], plain=True)),
    "Aeolian rock": ("Natural minor, i–VII–VI–VII", _h("minor", "Loop", 0.5, 0.45, [1, 7, 6, 7], plain=True)),
    "Dorian vamp": ("Dorian, i–IV back and forth, two bars each", _h("dorian", "Loop", 0.75, 0.8, [1, 4])),
    "Blues-rock": ("Mixolydian, I–IV–V–IV, two bars each; the V borrowed, major", _h("mixolydian", "Loop", 0.75, 0.5, [1, 4, "V", 4], plain=True)),
    "Solventless Hop in four": ("Major, Solventless Hop's chart: an A part of 8 bars, a B part of 10; plain triads, E and E7 borrowed",
                                _h("major", "Loop", 1.0, 0.0, HOP_IN_FOUR, plain=True)),
    "Bluegrass": ("Major, I–IV–I–V | I–IV–V–I, a chord a bar, plain triads: a half cadence, then home",
                  _h("major", "Loop", 1.0, 0.0, [1, 4, 1, 5, 1, 4, 5, 1], plain=True)),
    "Phrygian drone": ("Phrygian, i and ♭II, eight bars each: techno", _h("phrygian", "Loop", 0.25, 0.3, [1, 2])),
    # the tunes (ambient/tunes.py)
    **{t.name: (f"{t.name}'s chart, one time through as it is played", _tune_h(t))
       for t in TUNES.values()},
    # ... and some of them in another genre (ambient/genres.py): in equal temperament, as its instruments are made, if nobody chooses
    **{t.name: (f"{t.name}: its chart in that music's chords",
                _tune_h(t)) for t in IN_GENRES.values()},
}

MELODY = {
    # Found by scoring settings against the traits of a bluegrass break: running
    # notes, chord tones on beats 1 and 3, mostly steps with skips through the
    # chord, few repeated notes, about half the phrases led into, a new line
    # each pass. Notes 0.87: past busy, running; 1 is frenetic.
    "Bluegrass break": ("Running two-bar phrases, new each time round: runs and chord outlines, chord tones on the beat",
                        _m("Phrases", 0.87, 0.45, phrase=0.3, variation=0.8, range=0.45, leaps=0.42, syncopation=0.35,
                           pickups=0.2)),
    # A tune's own melody (ambient/breaks.py). The rest is for the bars it takes from the free line, and for a harmony
    # that is no tune's: found by scoring settings against three fiddle tunes, each over its own chart, two bars of a
    # tune to a bar (notes a bar, where in the bar they fall and how far apart, steps against skips and leaps, the span,
    # chord tones on beats 1 and 3).
    "The tune in two": ("The tune's own melody, decorated and played with, a little further from it each time round",
                        _m("Tune", 0.83, 0.26, phrase=0.65, variation=0.87, range=0.46, leaps=0.46, syncopation=0.33,
                           pickups=0.8, pull=0.75)),
    "The tune in three": ("A waltz's own melody, decorated and played with, a little further from it each time round",
                          _m("Tune", 0.45, 0.3, phrase=0.55, variation=0.6, range=0.45, leaps=0.4, syncopation=0.1,
                             pickups=0.6, pull=0.75)),
    "The tune at rest": ("The tune's own melody, for a band that takes it slowly; over other chords, a few long notes",
                         _m("Tune", 0.2, 0.45, phrase=0.8, variation=0.4, range=0.5, leaps=0.35, syncopation=0.05, pickups=0.3, pull=0.75)),
    "Sparse": ("Scattered notes, few", _m(notes=0.2)),
    "Scattered": ("Scattered notes, wandering", _m(notes=0.35)),
    "Song": ("Phrases that ask and answer, mid-range",
             _m("Phrases", 0.45, phrase=0.55, variation=0.3, range=0.5, leaps=0.3, syncopation=0.2, pickups=0.5)),
    "Lyrical": ("Long phrases, wide, leaning into the bar",
                _m("Phrases", 0.35, 0.45, phrase=0.8, variation=0.35, range=0.6, leaps=0.4, syncopation=0.1, pickups=0.6)),
    "Questions": ("Short phrases, two bars each, with pickups",
                  _m("Phrases", 0.4, phrase=0.3, variation=0.4, range=0.5, leaps=0.35, syncopation=0.25, pickups=0.7)),
    "Riff": ("A one-bar riff, syncopated, changing slowly",
             _m("Motif", 0.55, 0.55, phrase=0.55, variation=0.35, range=0.5, leaps=0.45, syncopation=0.6, pickups=0.4)),
    "Hook": ("A simple figure, close, repeating",
             _m("Motif", 0.55, 0.65, phrase=0.55, variation=0.25, range=0.35, leaps=0.3, syncopation=0.15, pickups=0.3)),
    "Busy": ("A busy line that keeps changing",
             _m("Motif", 0.65, 0.6, phrase=0.55, variation=0.45, range=0.6, leaps=0.5, syncopation=0.5, pickups=0.3)),
}

BEAT = {
    "Still": ("No drums, held bass and chords, slow", _b(0.2)),
    "Heartbeat": ("Slow, a soft heartbeat", _b(0.18, pulse="Heartbeat")),
    "Glints": ("Slow, glints on random sixteenths", _b(0.26, pulse="Glints")),
    "Arp drift": ("An eighth-note arpeggio, no drums", _b(0.34, pulse="Arp")),
    "Ambient pulse": ("A soft kick and hats under held chords", _b(0.25, "Pulse")),
    "Chamber": ("No drums: the bass on 1 and 3, an arpeggio", _b(0.38, bass="Root–fifth", pulse="Arp", pump=0.0)),
    "Folk": ("No drums: fingerpicked chords, the bass on 1 and 3", _b(0.45, bass="Root–fifth", chords="Travis", pump=0.0)),
    "Bluegrass": ("No drums: a bass walking into each chord, boom-chick guitar, a banjo roll, a touch of swing",
                  _b(0.65, bass="Walk-ups", chords="Boom-chick", pulse="Roll", swing=0.1, pump=0.0)),
    "Bluegrass in two": ("No drums, for a tune laid in two (two of its bars to a bar): the bass on its downbeats, "
                         "the chop on its 2 and 4, a banjo roll in its eighths",
                         _b(0.05, bass="Walk-ups", chords="Offbeat", pulse="Roll", swing=0.1, pump=0.0)),
    "Waltz": ("No drums, in three: a low note and two strums, a bass walking into each chord",
              _b(0.4, bass="Walk-ups", chords="Boom-chick", pump=0.0)),
    "Slow waltz": ("No drums, in three: fingerpicked chords, the bass on 1", _b(0.25, bass="Root–fifth", chords="Travis", pump=0.0)),
    "Country": ("A brushed train beat, a bass walking into each chord, boom-chick guitar",
                _b(0.55, "Train", "Walk-ups", "Boom-chick", swing=0.05, pump=0.0)),
    "Lo-fi": ("Downtempo drums, swung, laid back", _b(0.33, "Downtempo", swing=0.55, pump=0.2)),
    "Reggae": ("One drop, a dub bass, chords on the off-beats", _b(0.25, "One drop", "Dub", "Offbeat", swing=0.2, pump=0.1)),
    "Rock": ("Rock drums, eighth-note bass, strummed chords", _b(0.5, "Rock", "Eighths", "Strum", pump=0.1)),
    "Funk": ("Funk drums and bass, comping chords", _b(0.5, "Funk", "Funk", "Comp", swing=0.25, pump=0.15)),
    "Jazz": ("Swing ride, a walking bass, comping", _b(0.6, "Swing", "Walking", "Comp", swing=0.65, pump=0.0)),
    "Disco": ("Four on the floor, octave bass, off-beat chords", _b(0.68, "Disco", "Octaves", "Offbeat", pump=0.3)),
    "Breaks": ("Broken beat, rolling bass", _b(0.75, "Breaks", "Rolling", swing=0.15, pump=0.35)),
    "House": ("Four on the floor, off-beat bass, chord stabs", _b(0.72, "House", "Offbeat", "Stabs", swing=0.2, pump=0.5)),
    "Techno": ("Techno drums, an acid line, a sixteenth arpeggio", _b(0.8, "Techno", "Acid line", pulse="Arp 16ths", pump=0.6)),
    "Trance": ("Four on the floor, rolling bass, pumping", _b(0.88, "House", "Rolling", pulse="Arp 16ths", pump=0.75)),
    "Trap": ("Half-time kick and snare, hat rolls, an 808 line", _b(0.9, "Trap", "Half-time", pump=0.2)),
    "Tresillo": ("Half-time drums, a 3+3+2 bass", _b(0.45, "Half-time", "Tresillo", "Stabs", pump=0.3)),
    "Gypsy jazz": ("No drums: a rhythm guitar that pumps, a bass in two, a second guitar that answers and takes a solo",
                   _b(0.5, bass="Swing two", chords="La pompe", pulse="Second line", swing=0.55, pump=0.0)),
    "Tango": ("No drums: a bass and a guitar in four short quarters, leaning on 1 and 3, and a second player who sings, answers and runs",
              _b(0.76, bass="Marcato", chords="Marcato", pulse="Second line", pump=0.0)),
    "Riddim": ("Dub: a kick and a stick that leave the first beat empty, a bass with a line of its own, an organ and a guitar between the beats",
               _b(0.25, "Riddim", "Riddim", "Skank", pulse="Second line", pump=0.0)),
    "Bossa nova": ("A guitar whose thumb and fingers are the beat, a bass in two, a brush and a cross-stick; a second player takes over the tune",
                   _b(0.82, "Bossa nova", "Bossa nova", "Bossa nova", pulse="Second line", pump=0.0)),
    "Acid techno": ("Four on the floor and a 303 on one note; every eight bars something comes in or goes out",
                    _b(0.88, "Acid techno", "Acid techno", "Acid techno", pump=0.45)),
    "Techno punk": ("Fast and straight: a guitar and a bass in downstroked eighths, and a kit; a second guitar goes along with the tune, and shouts",
                  _b(0.42, "Techno punk", "Techno punk", "Techno punk", pulse="Second line", pump=0.0)),
    "New Orleans": ("A banjo on all four beats, a tuba in two, and press rolls over a big bass drum; two more horns around the one with the tune",
                    _b(0.3, "New Orleans", "New Orleans", "New Orleans", pulse="Second line", swing=0.9, pump=0.0)),
    "Math rock": ("Straight and busy, for odd bars: a kick and a bass that go where the tune leans, and a second guitar in its gaps",
                  _b(1.0, "Math rock", "Math rock", "Math rock", pulse="Second line", pump=0.0)),
    "Ambient": ("No beat: a held note and its fifth, soft voices over them that come one after another, and a second player who has the tune by turns",
                _b(0.05, bass="Ambient", chords="Ambient", pulse="Second line", pump=0.0)),
    "Irish traditional": ("The guitar marks the pulse on its low strings and brushes the high strings in between",
                          _b(0.6, chords="Irish strum", pump=0.0)),
}

SOUND = {
    "Ambient pads": ("Warm pad, sub bass, bells, wind", _s(("Warm", 0.7), ("Sub", 0.5), ("Bell", 0.5), ("Wind", 0.3))),
    "Glass": ("FM glass, kalimba, a stream, a big echo",
              _s(("Glass", 0.6), ("Sub", 0.4), ("Kalimba", 0.6), ("Stream", 0.25), ("Glint", 0.4),
                 space=0.8, echo=0.5, bright=0.7, motion=0.5, drive=0.05)),
    "Dawn": ("Glass pad, bells, wind, bright and wide",
             _s(("Glass", 0.7), ("Sub", 0.4), ("Bell", 0.5), ("Wind", 0.25), space=0.7, echo=0.3, bright=0.6)),
    "Choir": ("Voices, a fifths drone, a flute, wind",
              _s(("Choir", 0.7), ("Fifths", 0.5), ("Flute", 0.4), ("Wind", 0.3), ("Thump", 0.35),
                 space=0.7, echo=0.25, motion=0.4)),
    "Deep": ("A dark warm pad, a fifths drone, waves; no melody",
             _s(("Warm", 0.8), ("Fifths", 0.6), (OFF, 0.5), ("Waves", 0.35), space=0.8, echo=0.1, bright=0.2, motion=0.2)),
    "Rainy room": ("Organ, soft bass, felt piano, rain",
                   _s(("Organ", 0.5), ("Soft", 0.4), ("Felt", 0.6), ("Rain", 0.45), space=0.5, echo=0.15, bright=0.35)),
    "Night": ("Warm pad, plucks, vinyl, long echoes",
              _s(("Warm", 0.6), ("Soft", 0.5), ("Pluck", 0.3), ("Vinyl", 0.4), ("Pluck", 0.5),
                 space=0.5, echo=0.6, bright=0.45, motion=0.4)),
    "Temple": ("Air, a fifths drone, bells, a thump",
               _s(("Air", 0.6), ("Fifths", 0.5), ("Bell", 0.6), (OFF, 0.3), ("Thump", 0.35), space=0.8, echo=0.3, motion=0.25)),
    "Lo-fi": ("Electric piano, soft bass, felt, vinyl, an acoustic kit",
              _s(("Keys", 0.5), ("Soft", 0.45), ("Felt", 0.55), ("Vinyl", 0.4), drums=("Acoustic", 0.55),
                 space=0.45, echo=0.2, bright=0.35, drive=0.25)),
    "Synths": ("Supersaws, a synth bass, a saw lead, bright",
               _s(("Supersaw", 0.6), ("Synth", 0.55), ("Saw stack", 0.6), pulse=("Synth pluck", 0.35),
                  drums=("Electronic", 0.65), space=0.55, echo=0.4, bright=0.65, motion=0.45, drive=0.3)),
    "Acid": ("Synth stabs, a 303, synth plucks",
             _s(("Synth stab", 0.45), ("Acid", 0.6), ("Synth pluck", 0.4), pulse=("Pluck", 0.3),
                drums=("Electronic", 0.75), space=0.35, echo=0.45, bright=0.5, motion=0.5, drive=0.5)),
    "Deep house": ("Synth stabs, a Moog bass, a lead",
                   _s(("Synth stab", 0.6), ("Moog", 0.6), ("Lead", 0.5), drums=("Electronic", 0.7),
                      space=0.4, echo=0.35, bright=0.4, drive=0.25)),
    "Reese": ("A Reese bass under a dark pad: drum and bass",
              _s(("Warm", 0.45), ("Reese", 0.65), ("Sync lead", 0.45), drums=("Electronic", 0.7),
                 space=0.45, echo=0.3, bright=0.45, motion=0.5, drive=0.35)),
    "String ensemble": ("A string section, an upright bass, a violin line, pizzicato",
                        _s(("Strings", 0.7), ("Upright", 0.55), ("Strings", 0.65), pulse=("Pluck", 0.3),
                           drums=("Acoustic", 0.45), space=0.65, echo=0.1, bright=0.45, motion=0.35, drive=0.0)),
    "Rock band": ("Strummed overdriven guitar, electric bass, organ lead, a kit",
                  _s(("Guitar", 0.65), ("Electric", 0.6), ("Organ lead", 0.55), drums=("Acoustic", 0.75),
                     space=0.35, echo=0.15, bright=0.55, motion=0.2, drive=0.45)),
    "Jazz trio": ("Piano, upright bass, vibes, brushes on a kit",
                  _s(("Piano", 0.55), ("Upright", 0.65), ("Vibes", 0.6), drums=("Acoustic", 0.5),
                     space=0.4, echo=0.05, bright=0.45, drive=0.05)),
    "Funk band": ("Electric piano, electric bass, brass, a kit",
                  _s(("Keys", 0.55), ("Electric", 0.65), ("Brass", 0.6), drums=("Acoustic", 0.7),
                     space=0.35, echo=0.1, bright=0.55, motion=0.2, drive=0.3)),
    "Dub": ("Organ, a deep sub, a melodica-like organ lead, lots of echo",
            _s(("Organ", 0.5), ("Sub", 0.65), ("Organ lead", 0.5), drums=("Acoustic", 0.6),
               space=0.5, echo=0.65, bright=0.35, drive=0.2)),
    # The band sounds' rhythm guitar sits 6 dB under the lead.
    "String band": ("Acoustic guitar, upright bass, a fiddle out front, a banjo; a small dry room",
                    _s(("Acoustic guitar", 0.22), ("Upright", 0.4), ("Fiddle", 1.0), (OFF, 0.3), ("Banjo", 0.8),
                       drums=("Acoustic", 0.5), space=0.3, echo=0.0, bright=0.55, motion=0.15, drive=0.0)),
    "Folk": ("Fingerpicked acoustic guitar, a soft upright bass, harmonica",
             _s(("Acoustic guitar", 0.35), ("Upright", 0.35), ("Harmonica", 1.0), drums=("Acoustic", 0.5),
                space=0.4, echo=0.05, bright=0.5, drive=0.0)),
    "Country band": ("Acoustic guitar, upright bass, a dobro lead, a banjo's rolls, brushes on a kit",
                     _s(("Acoustic guitar", 0.18), ("Upright", 0.4), ("Dobro", 1.0), pulse=("Banjo", 0.4),
                        drums=("Acoustic", 0.3), space=0.35, echo=0.1, bright=0.5, motion=0.15, drive=0.0)),
    "Chip": ("8-bit: square waves, a synth bass",
             _s(("Synth stab", 0.3), ("Synth", 0.5), ("Chip", 0.7), pulse=("Chip", 0.3), drums=("Electronic", 0.6),
                space=0.25, echo=0.15, bright=0.7, motion=0.2, drive=0.2)),
    "Hot club": ("Two acoustic guitars, an upright bass and a fiddle, close together",
                 _s(("Acoustic guitar", 0.28), ("Upright", 0.42), ("Fiddle", 1.0), pulse=("Acoustic guitar", 0.8),
                    drums=("Acoustic", 0.5), space=0.22, echo=0.0, bright=0.6, motion=0.1, drive=0.0)),
    "Tango quartet": ("A nylon-string guitar, an upright bass, a fiddle, and a harmonica in the place of a bandoneon, in a small hall",
                      _s(("Nylon guitar", 0.4), ("Upright", 0.6), ("Fiddle", 1.0), pulse=("Harmonica", 0.8),
                         drums=("Acoustic", 0.5), space=0.32, echo=0.0, bright=0.55, motion=0.1, drive=0.0)),
    "Dub band": ("An organ, an electric bass, a harmonica in the place of a melodica, an electric guitar and a drum kit, and a long echo",
                 _s(("Organ", 0.5), ("Electric", 0.7), ("Harmonica", 0.9), pulse=("Electric guitar", 0.6),
                    drums=("Jazz kit", 0.6), space=0.5, echo=0.65, bright=0.4, motion=0.1, drive=0.15)),
    "Bossa nova group": ("A nylon-string guitar, a flute, vibes, an upright bass and a few drums, close and nearly dry",
                         _s(("Nylon guitar", 0.36), ("Upright", 0.5), ("Flute", 1.0), pulse=("Vibes", 0.5),
                            drums=("Jazz kit", 0.6), space=0.12, echo=0.0, bright=0.4, motion=0.1, drive=0.0)),
    "Two 303s": ("Two 303s, a drum machine, and a string machine for when they are out, with a little echo",
                 _s(("Strings", 0.7), ("Acid", 0.38), ("Acid", 0.95), drums=("Electronic", 0.42),
                    space=0.25, echo=0.3, bright=0.5, motion=0.3, drive=0.2)),
    "Techno punk band": ("Two overdriven guitars and a third with the tune, an electric bass and a drum kit in a small room",
                  _s(("Guitar", 0.28), ("Electric", 0.38), ("Guitar", 0.75), pulse=("Guitar", 0.33), drums=("Acoustic", 0.4),
                     space=0.1, echo=0.0, bright=0.7, motion=0.0, drive=0.45)),
    "New Orleans band": ("A trumpet, a clarinet and a trombone, a banjo, a tuba and a drum kit, in a wooden hall",
                         _s(("Banjo", 0.3), ("Tuba", 0.75), ("Trumpet", 1.0), pulse=("Clarinet", 0.85), drums=("Jazz kit", 0.6),
                            space=0.24, echo=0.0, bright=0.55, motion=0.1, drive=0.0)),
    "Math rock band": ("Two clean electric guitars on either side, an electric bass and a drum kit, in a room, with an echo for when they are nearly alone",
                       _s(("Electric guitar", 0.36), ("Electric", 0.46), ("Electric guitar", 1.0), pulse=("Electric guitar", 0.55), drums=("Jazz kit", 0.42),
                          space=0.18, echo=0.25, bright=0.55, motion=0.0, drive=0.0)),
    "Felt and dobro": ("A felt piano, a dobro, a warm pad, a low fifth and a little wind, in a room that rings for a long time",
                       _s(("Warm", 0.5), ("Fifths", 0.4), ("Felt", 1.0), ("Wind", 0.1), pulse=("Dobro", 0.7), drums=("Acoustic", 0.4),
                          space=0.9, echo=0.15, bright=0.3, motion=0.4, drive=0.0)),
    "Trap": ("An 808, dark keys, a bell lead",
             _s(("Keys", 0.45), ("808", 0.7), ("Bell", 0.5), drums=("Electronic", 0.7),
                space=0.4, echo=0.25, bright=0.4, drive=0.35)),
    "Fiddle and guitar": ("A fiddle over a steel-string acoustic guitar in a small room",
                          _s(("Acoustic guitar", 0.23), (OFF, 0.4), ("Fiddle", 1.0),
                             space=0.25, echo=0.0, bright=0.56, motion=0.1, drive=0.0)),
}


for _synth in dance.STYLES:
    _name = _synth.pattern
    BEAT[_name] = (_synth.about, _b((_synth.bpm - 50) / 100, _name, _name, _name, swing=_synth.swing, pump=_synth.pump))
    SOUND[_name] = (_synth.about, _s(_synth.pad, _synth.bass, _synth.lead, drums=("Electronic", _synth.kit),
                                    space=_synth.space, echo=_synth.echo, bright=_synth.bright, motion=_synth.motion, drive=_synth.drive))


def credit(t) -> dict:
    """Who made a tune, as CREDITS has it."""
    return {"text": t.credit, "terms": t.terms, "url": t.terms_url or t.source}


# The presets: each a whole sound, in a key, built from a part preset for each
# part (and anything set apart from them). The page applies all of one, or
# only the parts its toggles choose: just the beat of Bluegrass, say. Every
# part preset above is used by at least one, so every one can be reached.
# name: (what it is, key, harmony, melody, beat, sound, set apart)
WHOLE = {
    "Dawn": ("Lydian chords drifting under bells, wind, a wide room", "E", "Lydian glow", "Scattered", "Still", "Dawn", {}),
    "Deep": ("A dark, slow pad over a drone, and waves", "C", "Deep", "Sparse", "Still", "Deep", {"shape": {"tempo": 0.16}}),
    "Rain": ("Dorian organ, felt piano notes, rain", "A", "Modal", "Scattered", "Still", "Rainy room", {}),
    "Glass": ("Whole-tone glass and kalimba, glints, a long echo", "F#", "Whole tone", "Scattered", "Glints", "Glass", {}),
    "Drift": ("Voices over a fifths drone, a flute now and then", "D", "Drift", "Sparse", "Still", "Choir", {}),
    "Soft pulse": ("Warm pads and bells over a soft kick and hats", "D", "Drift", "Scattered", "Ambient pulse", "Ambient pads", {}),
    "Night drive": ("Phrygian chords, a running arpeggio, vinyl, long echoes", "F", "Phrygian", "Sparse", "Arp drift", "Night", {}),
    "Temple": ("A Japanese scale, very slow, bells and a heartbeat", "G", "Hirajoshi", "Sparse", "Heartbeat", "Temple", {}),
    "Lo-fi": ("Swung downtempo, ii–v–i on electric piano, vinyl", "A", "ii–v–i", "Scattered", "Lo-fi", "Lo-fi", {}),
    "Breaks": ("Broken beats, a rolling Reese bass, an Aeolian riff", "E", "Aeolian rock", "Riff", "Breaks", "Reese", {}),
    "Deep house": ("Four on the floor, Dorian chord stabs, a Moog bass", "F", "Dorian vamp", "Sparse", "House", "Deep house", {}),
    "Techno": ("Techno drums, an acid line, two Phrygian chords", "A", "Phrygian drone", "Sparse", "Techno", "Acid", {}),
    "Trance": ("Epic minor chords on supersaws, rolling bass, pumping", "C", "Epic minor", "Scattered", "Trance", "Synths", {}),
    "Epic": ("Epic minor chords, short questioning phrases, rock drums", "D", "Epic minor", "Questions", "Rock", "Synths", {}),
    "Song": ("A major ballad with a felt-piano line that asks and answers", "D", "Ballad", "Song", "Still", "Rainy room",
             {"layers": {"melody": {"voice": "Felt", "level": 0.75}, "texture": {"voice": OFF, "level": 0.3}}}),
    "Nocturne": ("Minor cycles, an electric piano line, slow", "A", "Minor ballad", "Song", "Still", "Rainy room",
                 {"shape": {"tempo": 0.18}, "layers": {"melody": {"voice": "E. piano", "level": 0.75},
                                                       "pad": {"voice": "Air", "level": 0.35},
                                                       "texture": {"voice": "Waves", "level": 0.15}}}),
    "Music box": ("Pachelbel's Canon, a simple vibes hook, glints", "F", "Canon", "Hook", "Glints", "Glass",
                  {"layers": {"melody": {"voice": "Vibes", "level": 0.75}}, "shape": {"tempo": 0.4}}),
    "Elegy": ("Long minor cycles, a string section, long phrases", "C", "Elegy", "Lyrical", "Still", "String ensemble", {}),
    "Strings": ("A string section and pizzicato, a lyrical line", "D", "Ballad", "Lyrical", "Chamber", "String ensemble", {}),
    "Anthem": ("I–V–vi–IV on supersaws, a saw lead, pumping", "G", "Pop", "Song", "Trance", "Synths", {"shape": {"tempo": 0.78}}),
    "Chiptune": ("Doo-wop chords in 8-bit, a busy square-wave line", "C", "Doo-wop", "Busy", "Breaks", "Chip", {"shape": {"tempo": 0.85}}),
    "Rock band": ("Blues-rock I–IV–V–IV, guitar, bass, kit, an organ riff", "G", "Blues-rock", "Riff", "Rock", "Rock band", {}),
    "Jazz club": ("A swing turnaround, walking bass, piano and vibes", "C", "Jazz", "Song", "Jazz", "Jazz trio", {}),
    "Funk": ("A Dorian vamp, funk drums and bass, keys and brass", "E", "Dorian vamp", "Riff", "Funk", "Funk band", {}),
    "Disco": ("Four on the floor, an octave bass, a Dorian riff", "A", "Dorian vamp", "Riff", "Disco", "Funk band", {}),
    "Reggae": ("One drop, a dub bass, organ off-beats, echo", "A", "Dorian vamp", "Sparse", "Reggae", "Dub", {}),
    "Dembow": ("A 3+3+2 bass under half-time drums, synths", "A", "Aeolian rock", "Riff", "Tresillo", "Synths", {}),
    "Trap": ("Half-time with hat rolls, an 808, dark keys", "F", "Epic minor", "Sparse", "Trap", "Trap", {}),
    "Bluegrass": ("Solventless Hop's chords, a new line over them each time round, a string band", "C",
                  "Solventless Hop in four", "Bluegrass break", "Bluegrass", "String band", {}),
    "Folk song": ("Fingerpicked guitar, a harmonica line", "D", "Ballad", "Song", "Folk", "Folk", {}),
    "Country": ("A train beat on brushes, boom-chick guitar, a dobro", "G", "Bluegrass", "Song", "Country", "Country band", {}),
}

# Catalog copy only. Instruments, charts and settings come from the score and the same player as any import.
ABOUT = {
    "Cedar Point Reel": "A reel on a flatpicked guitar, over a mandolin's chop, a bass and a quiet banjo",
    "Chatbot Psychosis": "A swung fiddle tune in E minor, in three eight-bar parts",
    "Cognitive Surrender": "A minor fiddle tune, swung, on a dobro, with a string band",
    "Solventless Hop": "A swung hop on a banjo, over guitar and bass",
    "Mode Collapse": "A quick minor waltz on a fiddle, a low note and two strums under it",
    "Perplexity Waltz": "A slow waltz on a harmonica, over a fingerpicked guitar",
    "Red Wing": "A song of 1907 on a dobro, with a string band",
    "Down Yonder": "A song of 1921 on a dobro, quick, with a string band",
    "Big Sciota": "An old-time reel on a dobro, with a string band",
    "Em's Dash": "A jig in E minor for fiddle and guitar",
    "Shitposter's Hornpipe": "A swung hornpipe in G with a four-note pickup",
    "Golden Land o' Dreams": "A swinging fiddle tune in C with three strains of increasing length",
    "Lando's Wager": "A fiddle tune in B minor with a half-bar rest at the end of each phrase",
}

# Who made what a preset plays, for the page: words, and the terms it is under (with a link) or where it was published
CREDITS = {
    **{t.name: credit(t) for t in (TUNES | IN_GENRES).values()},
    "Bluegrass": {"text": "Solventless Hop's chords by Sage Ross", "terms": HOP.terms, "url": HOP.terms_url},
}

def tune_parts(t) -> tuple:
    """A score and an optional genre determine the whole band's settings."""
    if genre := genres.of(t):
        melody, beat, sound, apart = genre.preset
    else:
        source = TUNES[t.of] if t.put else t
        waltz = source.metre == 3
        melody = "The tune in three" if waltz else "The tune in two"
        beat = ("Waltz" if t.tempo >= 0.6 else "Slow waltz") if t.metre == 3 else "Bluegrass in two" if t.k == 2 else "Bluegrass"
        sound, apart = "Folk" if waltz and source.tempo < 0.6 else "String band", {}
        if t.jig:
            beat, sound = "Irish traditional", "Fiddle and guitar"
        if source.lead == "Dobro":
            sound = "Country band"
        elif source.lead == "Banjo":
            apart = {"layers": {"melody": {"voice": "Banjo"}}, "beat": {"pulse": OFF}}
        elif source.lead == "Acoustic guitar":
            apart = {"layers": {"melody": {"voice": "Acoustic guitar"}, "pad": {"voice": "Mandolin", "level": 0.3},
                                "pulse": {"level": 0.35}}}
        elif source.lead in ("Fiddle", "Harmonica", "Mandolin"):
            apart = {"layers": {"melody": {"voice": source.lead}}}
    return _tune_h(t), melody, beat, sound, {**apart, "shape": {**apart.get("shape", {}), "tempo": t.tempo, "swing": t.swing}}


# Keep the preset order stable for seeded choices. New scores work before they have a description.
_catalogue = {n: TUNES[n] for n in ABOUT if n in TUNES}
for _name, _t in (_catalogue | TUNES | IN_GENRES).items():
    _about = f"{_t.of} by {genres.of(_t).about}" if _t.genre else ABOUT.get(_name, _name)
    WHOLE[_name] = (_about, _t.key, *tune_parts(_t))


# What a preset can bring, toggle by toggle: the key, and each part's settings
ASPECTS = {"key": ("Key", ["key"]), **{part: (name, paths) for part, (name, paths) in PARTS.items()}}

BY_PART = {"harmony": HARMONY, "melody": MELODY, "beat": BEAT, "sound": SOUND}
