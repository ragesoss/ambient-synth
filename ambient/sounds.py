"""The parts, the voices that can play them, and the patterns they play.

A part (chords, bass, melody, rhythm, drums, atmosphere) has a voice (who
plays it: its sound, in the Sound tab) and, for the parts in time, a
pattern (what rhythm it plays, in the Beat tab). Any voice can play any of
its part's patterns: an upright bass can walk or play a house offbeat.

Each voice: (Csound instrument, loudness trim in dB, how it is made). Trims
bring a part's voices to about the same loudness at the same level: pad -27,
bass -24, melody -37, texture -36 and pulse -34 dBFS gated rms alone at
level 1 and volume 1. Pattern gains (dB) make up for how much of the time a
pattern sounds, measured with one voice.
"""

from . import dance, samples

LABELS = {
    "pad": ("Chords", "the chord's notes: held as a pad, or played in a rhythm"),
    "bass": ("Bass", "the low part: the chord's root and the notes around it"),
    "melody": ("Melody", "the line: single notes from the scale, some from the chord"),
    "texture": ("Atmosphere", "a continuous noise texture, not tuned to the key"),
    "pulse": ("Rhythm part", "a pitched part in time: an arpeggio, glints, a heartbeat"),
    "drums": ("Drums", "a drum kit on the beat grid: kick, snare, clap, hats, rim"),
}

# Chord voices: "held" voices take an attack, a release and a chord number
# (to fade when the chord is replaced); "struck" ones sound and die away.
HELD, STRUCK = "held", "struck"

LAYERS: dict[str, dict[str, tuple]] = {
    "pad": {
        "Warm": (11, +0.7, "Subtractive: three detuned oscillators (two sawtooth, one triangle) through a low-pass filter.", HELD),
        "Glass": (12, -2.0, "FM synthesis: sine waves modulated at 2× and 3× their pitch. Brightness raises the FM index.", HELD),
        "Choir": (13, +7.5, "Two sawtooth waves through three vowel formant filters, moving between “ah” and “oo”, with a delayed vibrato.", HELD),
        "Organ": (14, -2.3, "Additive: organ-drawbar harmonics (1st to 8th), soft to bright, with a tremolo from Motion.", HELD),
        "Air": (15, +6.1, "Noise through narrow band-pass filters at the pitch and its octave, over a soft triangle wave.", HELD),
        "Supersaw": (17, +0.0, "Five detuned sawtooth waves per note: the big trance chord.", HELD),
        "Strings": (18, +2.4, "A string section: four detuned saws per note, a slow swell, vibrato, a bowed body resonance.", HELD),
        "Synth stab": (16, +10.5, "A short, bright hit: two detuned saws and a square, the filter closing fast.", STRUCK),
        "Keys": (70, +10.0, "FM electric piano: a bell-like attack that mellows as it decays.", STRUCK),
        "Piano": (35, +6.8, "Felt piano: harmonics 1-3 decaying at different rates, a soft hammer.", STRUCK),
        "Guitar": (82, +12.5, "Plucked strings through a body resonance, overdriven: strummed, the notes a little apart.", STRUCK),
        "Brass": (74, +2.9, "A brass section: saws through a filter that swells open.", STRUCK),
        "Acoustic guitar": (86, +12.6, "A clean acoustic guitar: plucked strings through the body's resonances, strummed or picked.", STRUCK),
        "Nylon guitar": (86, +12.6, "A classical guitar (without its recording: the acoustic guitar model).", STRUCK),
        "Mandolin": (84, +15.6, "A mandolin: paired strings, bright and short; good for the chop on 2 and 4.", STRUCK),
        "Banjo": (85, +16.1, "A banjo: bright plucks that die fast, with the drum head's twang.", STRUCK),
        "Electric guitar": (89, +10.3, "A clean electric guitar: plucked strings through an amplifier's loudspeaker.", STRUCK),
    },
    "bass": {
        "Sub": (21, -2.6, "A sine wave on the note, plus its octave: felt more than heard.", HELD),
        "Soft": (22, +0.4, "A sawtooth through a low-pass filter at 2-6× its pitch.", HELD),
        "Fifths": (23, +1.3, "Sine waves on the note and the 5th above, plus a detuned copy that beats slowly.", HELD),
        "Synth": (24, -2.4, "A sine and a filtered saw; the filter opens on accents.", HELD),
        "Acid": (25, +9.1, "A saw through a resonant, distorting low-pass swept on each note: a 303.", HELD),
        "Electric": (26, -4.6, "A fingered electric bass: saw and square through a filter that closes as the string decays.", HELD),
        "Upright": (27, -0.2, "A plucked double bass: a woody thump, a round tone, a quick decay.", HELD),
        "808": (28, +1.9, "A drum machine's bass: a sine that drops into pitch, long, saturated by Drive.", HELD),
        "Reese": (29, -6.1, "Two detuned saws beating against each other over a sine: drum and bass.", HELD),
        "Moog": (30, +9.6, "A saw and a square an octave down through a resonant ladder filter: a fat synth bass.", HELD),
        "Tuba": (40, -7.0, "A dull saw that opens for a moment as it is blown: round, and slow to speak.", HELD),
        "Wobble": (46, -1.5, "A steady sub with a resonant filter pulsing over it, one to three sweeps per note.", HELD),
        "Growl": (47, -3.0, "A deep sine under a voice made by frequency modulation and two moving resonances.", HELD),
    },
    "melody": {
        "Bell": (31, +1.7, "FM at an inharmonic 1 : 3.5 ratio plus a partial at 2.76×; the FM index decays like a struck bell."),
        "Pluck": (32, +15.2, "Karplus-Strong plucked string: a burst of noise in a delay loop tuned to the note."),
        "Kalimba": (33, +3.5, "A sine wave with a fast-decaying partial at 5.4× its pitch: the tine's click."),
        "Flute": (34, -5.4, "A sine wave and its octave with breath noise; vibrato starts after 0.4 s."),
        "Felt": (35, +1.5, "Harmonics 1-3 decaying at different rates, a soft hammer noise, through a low-pass filter."),
        "Lead": (36, +1.0, "A detuned saw and square with a delayed vibrato, in rhythm on the grid."),
        "Synth pluck": (37, +11.0, "A sawtooth with a fast-closing filter: short, percussive notes on the grid."),
        "E. piano": (70, +4.7, "FM electric piano: a bell-like attack that mellows as it decays, a little tremolo."),
        "Vibes": (71, +1.9, "Vibraphone: a struck bar (its 1st and 4th partials) with the motor's tremolo."),
        "Strings": (72, -1.1, "A bowed line: two detuned saws, a swell into each note, a delayed vibrato."),
        "Chip": (73, -0.5, "A square wave with a quick vibrato: 8-bit game music."),
        "Brass": (74, +3.8, "Saws with a filter that swells open: a synth horn."),
        "Sync lead": (75, +1.2, "A saw hard-synced to the note, its timbre sweeping down: an aggressive lead."),
        "Saw stack": (76, +0.1, "Three detuned saws, bright and wide: a trance lead."),
        "Marimba": (77, +5.6, "A wooden bar: partials at 1, 3.9 and 9.2 times the pitch, the upper ones dying fast."),
        "Steel drum": (78, +3.7, "A hammered pan: partials 1, 2 and 3 fading at different rates, with a shimmer."),
        "Harp": (79, +8.0, "A bright plucked string with a long ring."),
        "Voice": (80, -4.6, "A sung 'oo' opening to 'ah', through vowel formants, with vibrato."),
        "Organ lead": (81, -2.3, "Organ drawbars with a percussive click and a fast tremolo."),
        "Guitar": (82, +16.1, "A plucked string through a body resonance, a little overdriven."),
        "Fiddle": (83, +2.4, "A bowed string (a waveguide model) through a fiddle's body resonances; vibrato comes in on long notes."),
        "Mandolin": (84, +17.8, "Paired strings, picked; a long note played tremolo, the pick going back and forth."),
        "Banjo": (85, +16.5, "A bright pluck, quickly gone, with the drum head's twang."),
        "Acoustic guitar": (86, +16.5, "A clean flat-picked guitar string through the body's resonances."),
        "Nylon guitar": (86, +16.5, "A classical guitar (without its recording: the acoustic guitar model)."),
        "Dobro": (87, +12.9, "A slide guitar: each note slides up into its pitch, through a metal resonator."),
        "Harmonica": (88, -6.2, "Free reeds: a scoop into each note, breath, a hand vibrato on long notes."),
        "Trumpet": (38, -3.0, "A saw behind a filter that opens as the lips do, and the bell's resonance; vibrato comes late."),
        "Clarinet": (39, -7.0, "A square wave, for its odd partials, behind a soft filter; vibrato comes late."),
        "Trombone": (38, -2.5, "A trombone (without its recording: the trumpet's model, lower)."),
        "Acid": (19, +3.0, "The bass's 303 an octave or two up: a saw through a resonant, distorting low-pass swept on each note."),
        "Electric guitar": (89, +14.2, "A clean electric guitar: a plucked string through an amplifier's loudspeaker."),
    },
    "texture": {
        "Wind": (41, +3.0, "Noise through a band-pass filter whose centre drifts, about 350 Hz to 2.4 kHz."),
        "Rain": (42, +1.0, "Random clicks, 500-1000 a second, through a high band-pass filter, over low noise."),
        "Waves": (43, -10.2, "Noise through a low-pass filter that opens and closes about every 10 s, like surf."),
        "Vinyl": (44, +0.0, "Sparse crackle (6-16 clicks a second) and a little hiss."),
        "Stream": (45, -13.9, "Noise through narrow band-pass filters whose centres jump 20-45 times a second."),
    },
    # the rhythm part's voices: struck sounds, short notes
    "pulse": {
        "Pluck": (52, +10.6, "A short plucked string (Karplus-Strong)."),
        "Glint": (53, +5.0, "A tiny sine blip."),
        "Thump": (51, +3.6, "A soft low thump: a sine falling to its pitch."),
        "Synth pluck": (37, +8.9, "A sawtooth with a fast-closing filter."),
        "Marimba": (77, +6.1, "A wooden bar."),
        "Kalimba": (33, +5.7, "A thumb piano's tine."),
        "Vibes": (71, +6.5, "A vibraphone bar."),
        "Chip": (73, -5.6, "An 8-bit square wave."),
        "Banjo": (85, +13.4, "A banjo: bright, quick plucks."),
        "Mandolin": (84, +24.8, "A mandolin: paired strings, picked."),
        "Acoustic guitar": (86, +10.6, "A clean picked guitar string."),
        "Harmonica": (88, -3.0, "Free reeds, for a band's second player: they speak at once and hold."),
        "Guitar": (82, +10.0, "A plucked string through a body resonance, a little overdriven, for a band's second guitar."),
        "Clarinet": (39, -7.0, "A square wave behind a soft filter, for a band's second player."),
        "Trombone": (38, -2.5, "A saw behind a filter that opens as the lips do, for a band's third player."),
        "Electric guitar": (89, +8.3, "A plucked string through an amplifier's loudspeaker, for a band's second guitar."),
        "Dobro": (87, +12.9, "A slide guitar: each note slides up into its pitch, for a band's second player."),
    },
    # drum kits: the instrument for each part is in ambient/conductor.py, KITS
    "drums": {
        "Electronic": (0, +0.0, "A drum machine: a sine kick dropping in pitch, noise snare and claps, metallic hats."),
        "Acoustic": (0, +1.0, "A drum kit in a room: a deeper kick with a beater, a snare with wires, cymbal-like hats, a cross-stick."),
        "Jazz kit": (0, +1.0, "A drum kit in a room, as the acoustic one."),
    },
}

# What the parts in time play: pattern -> (gain dB, what it is, in four
# beats to the bar). The notes are in ambient/patterns.py.
PATTERNS: dict[str, dict[str, tuple[float, str]]] = {
    "drums": {
        "Pulse": (-1.8, "A soft kick on 1 and 3, a few hats and rim knocks: a heartbeat for ambient."),
        "Downtempo": (-1.3, "Kick, snare on 2 and 4, eighth-note hats, a rim: laid back, good with swing."),
        "Breaks": (-1.7, "A broken-beat kick, snare on 2 and 4, busy hats."),
        "Half-time": (-0.1, "Kick on 1, snare on 3: half the felt speed of the tempo."),
        "House": (-2.7, "Four on the floor, claps on 2 and 4, open hats between the beats."),
        "Techno": (-2.7, "Four on the floor, sixteenth hats, open hats between the beats, rim syncopations."),
        "Rock": (-2.0, "Kick on 1 and 3 (and the and of 3), snare on 2 and 4, eighth-note hats."),
        "Funk": (-2.0, "A syncopated kick, ghost notes on the snare, sixteenth hats."),
        "One drop": (-0.5, "Reggae: kick and cross-stick together on beat 3 only, hats between the beats."),
        "Disco": (-2.5, "Four on the floor, snare on 2 and 4, open hats on every off-beat."),
        "Trap": (-1.0, "A sparse kick, a snare on 3, hats in rolls of sixteenths."),
        "Swing": (5.5, "Jazz: a ride pattern (ding, ding-a ding), a feathered kick, ghost snare. Best with Swing up."),
        "Train": (0.0, "Country's train beat: brushed snare sixteenths, accented on the off-beats, a kick on 1 and 3."),
        "Riddim": (0.0, "Dub's kit: kick and stick together on 2 and 4, hats all through, and fills; with a band, whatever the mixing desk lets through."),
        "Bossa nova": (0.0, "Bossa nova: a brush on every eighth and a cross-stick, 3, 3, 4, 3 and 3 eighths apart over two bars. No kick."),
        "Acid techno": (0.0, "Four on the floor, sixteenth hats, claps, open hats between the beats; with a band, one part at a time, every eight bars."),
        "Techno punk": (0.0, "Fast and straight: a kick that skips, the snare on 2 and 4 (in three, on 2 and 3); with a band, half and twice as fast, fills and stops."),
        "New Orleans": (0.0, "Press rolls on 2 and 4 over a big bass drum; with a band, woodblock, rims and a choked cymbal too, another way for each player, and breaks."),
        "Math rock": (0.0, "Busy, with strokes that are hardly heard between the ones that count; with a band, the kick goes where the tune leans, and there are stops."),
    },
    "bass": {
        "Held": (0.0, "The chord's root, held as long as the chord."),
        "Root–fifth": (0.4, "The root on beat 1, the fifth below on beat 3: country, folk, a two-beat feel."),
        "Half-time": (0.6, "A long root, then a short one: the 808 line of trap and hip-hop."),
        "Eighths": (-1.8, "Steady eighth notes on the root: rock, punk, a driving pulse."),
        "Octaves": (-1.9, "Eighth notes jumping between the root and its octave: disco."),
        "Offbeat": (1.6, "Short notes between the beats: house and trance."),
        "Rolling": (-1.9, "Sixteenth notes skipping each beat: a galloping trance line."),
        "Tresillo": (-1.1, "Three plus three plus two: the syncopation under reggaeton, dembow, much pop."),
        "Funk": (-0.1, "Sixteenth-note syncopation: the root, octave pops, ghost notes, the seventh."),
        "Dub": (-0.4, "Reggae: rests on the one, then a slow melodic line around the chord."),
        "Walking": (-0.5, "Jazz: a note on every beat, stepping through the chord and leading into the next one."),
        "Arpeggio": (-1.9, "The chord's notes, one per eighth note, up then down."),
        "Acid line": (0.0, "A busy sixteenth-note line with octave jumps and accents, new each chord: acid house."),
        "Walk-ups": (0.0, "Root on 1, fifth on 3; into each new chord, a walk up or down the scale: bluegrass and country."),
        "Swing two": (0.0, "Root and fifth in two, a quarter into each new chord; under a genre's solos, a walk in four."),
        "Marcato": (0.0, "Tango: four short quarters, 1 and 3 leant on, with a drag into the bars that matter; now and then a syncopation."),
        "Riddim": (0.0, "Dub's own line, two bars long: up with the scale, a rest, and an answer from under it that leads into the next chord."),
        "Bossa nova": (0.0, "Two notes a bar: the root, and the fifth under it, longer and harder; now and then an eighth into the next one."),
        "Acid techno": (0.0, "A line on one note and its octave, for a 303: some steps leant on, some sliding into the next, the filter opening for minutes."),
        "Techno punk": (0.0, "The chord's root on every eighth; with a band, along with the guitar, and now and then two notes into the next chord."),
        "New Orleans": (0.0, "In two, for a tuba: the root and the fifth, short enough to breathe, and a few steps into a new chord; with a band, in four at the end."),
        "Math rock": (0.0, "With the kick: the root, its octave and its fifth; with a band, a line of its own too, a ninth and a tenth up, and stops."),
        "Ambient": (0.0, "One note and its fifth, held and held again, swelling and sinking; with a band, the key's own, for as long as the tune bears that."),
    },
    "chords": {
        "Held": (0.0, "The chord held for as long as it lasts (struck voices: once a bar)."),
        "Stabs": (-0.5, "Short hits on a syncopated rhythm, new each chord."),
        "Offbeat": (0.9, "Short hits between the beats: house organ, ska and reggae."),
        "Eighths": (-1.5, "Every eighth note, accented on the beat: pumping trance, rock."),
        "Strum": (-0.4, "Strummed down and up, the notes a few milliseconds apart: down, down-up, up-down-up."),
        "Comp": (5.5, "Jazz comping: a few short chords in the gaps, a new pattern each bar."),
        "Chop": (4.0, "Short, damped chords on beats 2 and 4: the mandolin chop of bluegrass."),
        "Boom-chick": (1.8, "A low root (and on beat 3 the fifth), then a strum on 2 and 4: country and bluegrass guitar."),
        "Travis": (1.7, "Fingerpicking: the thumb alternates root and fifth on the beats, fingers pick the chord between."),
        "Marcato": (0.0, "Tango's guitar: the chord on 1 and 3, leant on, and on 2 and 4 a stroke on dead strings."),
        "La pompe": (0.0, "Gypsy jazz's pump: a stroke down on 1 and 3 with a quick one up just before it, a hard one on 2 and 4, damped at once."),
        "Skank": (0.0, "Dub's organ: short chords between the beats, and quieter ones, lower, on every sixteenth between those."),
        "Bossa nova": (0.0, "Bossa nova's guitar: short chords, mostly off the beat, the next one half a beat early; with no bass, a thumb on 1 and 3."),
        "Acid techno": (0.0, "The chord's root and fifth, held low; with a band, only while the bass and the drum are out."),
        "Techno punk": (0.0, "Power chords, the root, its fifth and the octave, struck down on every eighth; with a band, muted, open, left to ring, or stopped."),
        "New Orleans": (0.0, "A banjo's: one stroke down on every beat, each let go before the next; with a band, stopped for the breaks."),
        "Math rock": (0.0, "Figures picked out of a held chord, one string at a time; with a band, in the gaps of the tune, in threes across the bars, or struck with it."),
        "Ambient": (0.0, "Held, and never all at once: its voices come in one after another; with a band, without what would rub against the tune."),
        "Irish strum": (0.0, "In jigs the guitar shifts the accent and leads into it with three quick brushes on the high strings. In reels and waltzes it alternates low strokes and chords."),
    },
    "pulse": {
        "Arp": (0.0, "An arpeggio: the chord's notes an octave up, one per eighth note, up then down."),
        "Arp 16ths": (-0.9, "The arpeggio in sixteenth notes."),
        "Glints": (7.0, "Notes on random sixteenths, two to three octaves above the chords."),
        "Heartbeat": (0.0, "Two soft notes a beat, low, like a heartbeat."),
        "Roll": (-3.0, "A banjo forward roll: sixteenths through the chord in threes (3 + 3 + 2), the thumb on a high drone."),
        "Alternating roll": (-3.1, "A banjo roll with the thumb on every other note, a drone on top."),
        "Second line": (8.0, "For a tune in another genre: the band's second player, who answers the melody and takes a solo in turn."),
    },
}

for _part in ("drums", "bass", "chords"):
    PATTERNS[_part].update({s.pattern: (0.0, s.about) for s in dance.STYLES})

OFF = "Off"

# The melody voices and bass lines in groups, for the page.
MELODY_GROUPS = {
    "Soft": ["Bell", "Kalimba", "Felt", "Flute", "Vibes", "Marimba", "Harp", "E. piano"],
    "Expressive": ["Strings", "Voice", "Organ lead", "Guitar", "Electric guitar", "Steel drum", "Pluck"],
    "Synth": ["Lead", "Synth pluck", "Chip", "Brass", "Sync lead", "Saw stack", "Acid"],
    "Acoustic": ["Fiddle", "Mandolin", "Banjo", "Acoustic guitar", "Nylon guitar", "Dobro", "Harmonica", "Trumpet", "Clarinet", "Trombone"],
}
BASS_GROUPS = {
    "Electronic": list(dance.PATTERNS),
    "Held": ["Held", "Root–fifth", "Walk-ups", "Swing two", "New Orleans", "Marcato", "Half-time", "Ambient"],
    "Driving": ["Eighths", "Octaves", "Offbeat", "Rolling", "Techno punk"],
    "Syncopated": ["Tresillo", "Funk", "Dub", "Riddim", "Bossa nova", "Math rock"],
    "Melodic": ["Walking", "Arpeggio", "Acid line", "Acid techno"],
}
# Which parts' patterns can be Off (no drums, no rhythm part); the others
# go quiet by their voice
PATTERN_OFF = {"drums", "pulse"}
# A genre's band's own patterns, and whose they are ("": any band's); and the voices that a part has for some. Evolution leaves them to those
# (ambient/genres.py)
OF_BANDS = {"La pompe": "gypsy jazz", "Swing two": "gypsy jazz", "Marcato": "tango", "Riddim": "dub", "Skank": "dub", "Bossa nova": "bossa nova",
            "Acid techno": "acid techno", "Techno punk": "techno punk", "New Orleans": "New Orleans jazz", "Math rock": "math rock", "Ambient": "ambient",
            "Irish strum": "Irish traditional", "Second line": "", **{s.pattern: s.NAME for s in dance.STYLES}}
FOR_BANDS = {("pulse", "Harmonica"): ("tango",), ("pulse", "Dobro"): ("ambient",), ("melody", "Acid"): ("acid techno",), ("pulse", "Guitar"): ("techno punk",),
             **dict.fromkeys([("melody", "Trumpet"), ("melody", "Clarinet"), ("melody", "Trombone"), ("pulse", "Clarinet"), ("pulse", "Trombone"),
                              ("bass", "Tuba")], ("New Orleans jazz",)),
             **dict.fromkeys([("melody", "Electric guitar"), ("pad", "Electric guitar")], ("math rock",)), ("pulse", "Electric guitar"): ("math rock", "dub"),
             ("drums", "Jazz kit"): ("math rock", "dub", "bossa nova", "New Orleans jazz"),
             ("bass", "Wobble"): ("dubstep", "brostep"), ("bass", "Growl"): ("brostep", "bass house")}
# The level channel a struck instrument reads (p6), when it plays another part
LEVEL = {"melody": 0, "pulse": 1, "pad": 2, "bass": 3}


def instr(layer: str, voice: str) -> int:
    """The voice's Csound instrument: its recording's (ambient/samples.py) if
    it has one and it is in, else its synthesized model's."""
    return samples.instrument(layer, voice) or LAYERS[layer][voice][0]


def about(layer: str, voice: str) -> str:
    v = samples.VOICES.get((layer, voice))
    return samples.SAMPLES[v[0]].about if v else LAYERS[layer][voice][2]


def kind(layer: str, voice: str) -> str:
    v = LAYERS[layer][voice]
    return v[3] if len(v) > 3 else STRUCK


def trim(layer: str, voice: str) -> float:
    """The voice's trim as an amplitude factor (a recording has its own)."""
    if samples.sampled(layer, voice):
        return 10 ** (samples.trim_db(layer, voice) / 20)
    return 10 ** (LAYERS[layer][voice][1] / 20)


# Melody voices in phrases and motifs (short notes on the grid): each brought
# to -30 dBFS gated rms alone at level 1, 3 dB under the chords, where
# scattered notes sit at -37: a shaped line is there to be followed.
PHRASE = {"Bell": +1.4, "Pluck": -1.9, "Kalimba": +2.1, "Flute": +7.9, "Felt": +2.7,
          "Lead": +4.2, "Synth pluck": +2.0, "E. piano": +3.4, "Vibes": +2.1, "Strings": +11.4,
          "Chip": +0.4, "Brass": +5.3, "Sync lead": +3.8, "Saw stack": +3.6, "Marimba": +1.9,
          "Steel drum": +1.3, "Harp": +0.7, "Voice": +8.4, "Organ lead": +6.2, "Guitar": -1.8,
          "Fiddle": +7.7, "Mandolin": +3.3, "Banjo": +1.5, "Acoustic guitar": -2.7, "Dobro": -1.2,
          "Harmonica": +7.6, "Acid": +2.0, "Trumpet": +6.0, "Clarinet": +6.0, "Trombone": +6.0, "Electric guitar": -2.0}


def phrase_trim(voice: str) -> float:
    if samples.sampled("melody", voice):
        return 10 ** (samples.PHRASE.get(voice, 0.0) / 20)
    return 10 ** (PHRASE.get(voice, 0.0) / 20)


def gain(part: str, pattern: str) -> float:
    """The pattern's gain as an amplitude factor."""
    return 10 ** (PATTERNS[part][pattern][0] / 20)
