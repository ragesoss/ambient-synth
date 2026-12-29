"""What the parts in time play: a bar of each pattern, in sixteenths, for four beats to the bar and for three. A bar of five
is a bar of three and half a bar of four, and a bar of seven is one of four and one of three (at the end).

Each table here is {beats: {pattern: ...}}. A row of hits is a string, a character to a sixteenth: a digit is a hit's
strength (1-9), "." a rest.
"""

DRUMS = {
    4: {
        "Pulse": {"kick": "8.......6.......", "hat": "....3.......3...", "rim": ".......3.......2"},
        "Downtempo": {"kick": "8.....6...8.....", "snare": "....8.......8...", "hat": "4.3.4.3.4.3.4.3.",
                      "rim": "...3.......3...."},
        "Breaks": {"kick": "9.....7...7.....", "snare": "....9.......9..4", "hat": "5.4.5.4.5.4.5.4."},
        "Half-time": {"kick": "9.........7.....", "snare": "........9.......", "hat": "4.4.4.4.4.4.4.4."},
        "House": {"kick": "9...9...9...9...", "clap": "....8.......8...", "ohat": "..6...6...6...6.",
                  "hat": ".3.3.3.3.3.3.3.3"},
        "Techno": {"kick": "9...9...9...9...", "clap": "....5.......5...", "ohat": "..6...6...6...6.",
                   "hat": "4545454545454545", "rim": "...4..4....4..4."},
        "Rock": {"kick": "9.......9.7.....", "snare": "....9.......9...", "hat": "6.4.6.4.6.4.6.4."},
        "Funk": {"kick": "9.....6...9..6..", "snare": "....9..3.3..9..3", "hat": "5353535353535353"},
        "One drop": {"kick": "........9.......", "rim": "........8.......", "hat": "..4...4...4...4."},
        "Disco": {"kick": "9...9...9...9...", "snare": "....8.......8...", "ohat": "..6...6...6...6.",
                  "hat": "4...4...4...4..."},
        "Trap": {"kick": "9......7..9.....", "snare": "........9.......", "hat": "4.4.4.4.4.4.4444"},
        "Swing": {"ohat": "6...4.5.6...4.5.", "kick": "3...............", "snare": ".......3.......3",
                  "hat": "....5.......5..."},
        "Train": {"kick": "8.......6.......", "snare": "2242224222422242"},
    },
    3: {
        "Pulse": {"kick": "8...........", "hat": "....3...3...", "rim": ".......3...2"},
        "Downtempo": {"kick": "8.....6.....", "snare": "........8...", "hat": "4.3.4.3.4.3.", "rim": "...3........"},
        "Breaks": {"kick": "9.....7...7.", "snare": "....9...9...", "hat": "5.4.5.4.5.4."},
        "Half-time": {"kick": "9.....7.....", "snare": "........9...", "hat": "4.4.4.4.4.4."},
        "House": {"kick": "9...9...9...", "clap": "....8...8...", "ohat": "..6...6...6.", "hat": ".3.3.3.3.3.3"},
        "Techno": {"kick": "9...9...9...", "clap": "........5...", "ohat": "..6...6...6.", "hat": "454545454545",
                   "rim": "...4..4....4"},
        "Rock": {"kick": "9.........6.", "snare": "....9...9...", "hat": "6.4.6.4.6.4."},
        "Funk": {"kick": "9.....6..6..", "snare": "....9..39..3", "hat": "535353535353"},
        "One drop": {"kick": "........9...", "rim": "........8...", "hat": "..4...4...4."},
        "Disco": {"kick": "9...9...9...", "snare": "....8...8...", "ohat": "..6...6...6.", "hat": "4...4...4..."},
        "Trap": {"kick": "9......7....", "snare": "........9...", "hat": "4.4.4.4.4444"},
        "Swing": {"ohat": "6...4.5.5...", "kick": "3...........", "snare": ".......3....", "hat": "....5...3..."},
        "Train": {"kick": "8...........", "snare": "224222422242"},
    },
}

# Bass lines: (step, chord tone, length in steps, strength). Chord tones: R the root, 3 5 7 the chord's next notes,
# 8 the octave, -5 the fifth below; ~ the root, or the fifth below in every other bar of the same chord. Walking,
# Walk-ups and Acid line are made as they go.
BASS_LINES = {
    4: {
        "Root–fifth": [(0, "R", 8, 1.0), (8, "-5", 8, 0.85)],
        "Half-time": [(0, "R", 10, 1.0), (10, "R", 6, 0.75)],
        "Eighths": [(k, "R", 2, 1.0 if k % 4 == 0 else 0.75) for k in range(0, 16, 2)],
        "Octaves": [(k, "R" if k % 4 == 0 else "8", 2, 1.0 if k % 4 == 0 else 0.85) for k in range(0, 16, 2)],
        "Offbeat": [(k, "R", 2, 1.0) for k in (2, 6, 10, 14)],
        "Rolling": [(k, "R", 1, (6 + k % 4) / 9) for k in range(16) if k % 4],
        "Tresillo": [(0, "R", 3, 1.0), (3, "R", 3, 0.8), (6, "5", 2, 0.8), (8, "R", 3, 0.95), (11, "R", 3, 0.8),
                     (14, "8", 2, 0.75)],
        "Funk": [(0, "R", 2, 1.0), (3, "R", 1, 0.45), (4, "8", 1, 0.95), (6, "R", 1, 0.7), (7, "5", 1, 0.5),
                 (10, "R", 2, 0.9), (12, "8", 1, 0.9), (13, "7", 1, 0.6), (14, "5", 2, 0.75)],
        "Dub": [(2, "R", 4, 0.95), (6, "R", 2, 0.7), (8, "5", 2, 0.8), (10, "8", 2, 0.75), (12, "3", 4, 0.85)],
        "Arpeggio": [(2 * i, tone, 2, 1.0 if i % 2 == 0 else 0.8)
                     for i, tone in enumerate(("R", "3", "5", "8", "5", "3", "R", "5"))],
    },
    3: {
        "Root–fifth": [(0, "~", 8, 1.0)],
        "Half-time": [(0, "R", 8, 1.0), (8, "R", 4, 0.75)],
        "Eighths": [(k, "R", 2, 1.0 if k % 4 == 0 else 0.75) for k in range(0, 12, 2)],
        "Octaves": [(k, "R" if k % 4 == 0 else "8", 2, 1.0 if k % 4 == 0 else 0.85) for k in range(0, 12, 2)],
        "Offbeat": [(k, "R", 2, 1.0) for k in (2, 6, 10)],
        "Rolling": [(k, "R", 1, (6 + k % 4) / 9) for k in range(12) if k % 4],
        "Tresillo": [(0, "R", 3, 1.0), (3, "R", 3, 0.8), (6, "5", 3, 0.8), (9, "8", 3, 0.75)],
        "Funk": [(0, "R", 2, 1.0), (3, "R", 1, 0.45), (4, "8", 1, 0.95), (6, "R", 1, 0.7), (7, "5", 1, 0.5),
                 (8, "8", 1, 0.9), (9, "7", 1, 0.6), (10, "5", 2, 0.75)],
        "Dub": [(2, "R", 4, 0.95), (6, "5", 2, 0.8), (8, "3", 4, 0.85)],
        "Arpeggio": [(2 * i, tone, 2, 1.0 if i % 2 == 0 else 0.8)
                     for i, tone in enumerate(("R", "3", "5", "8", "5", "3"))],
    },
}
BASS_SHORT = {"Offbeat": 0.75, "Funk": 0.8, "Rolling": 0.95}  # how much of its length a note sounds (else 0.92)

# Chord rhythms. Stabs and Comp choose among theirs.
STABS = {4: ["..8....8..8.....", "..8...8...8...8.", "8..8..8...8..8..", "..8..8....8..8.."],
         3: ["..8....8....", "..8...8...8.", "8..8..8..8..", "..8..8....8."]}
COMPS = {4: ["......6.....5...", "...6......6.....", "6.....5...6.....", "..5.......6..5..", "...5..6........."],
         3: ["......6.....", "...6......6.", "6.....5.....", "..5.......6.", "...5..6....."]}
CHORD_HITS = {4: {"Offbeat": "..8...8...8...8.", "Eighths": "9.6.8.6.9.6.8.6.", "Chop": "....8.......8..."},
              3: {"Offbeat": "..8...8...8.", "Eighths": "9.6.8.6.8.6.", "Chop": "....8...8..."}}
CHORD_LEN = {"Stabs": 3, "Offbeat": 1.5, "Eighths": 1.6, "Comp": 2, "Chop": 0.7}  # steps a hit sounds
STRUM = {4: {0: (1.0, "down"), 4: (0.8, "down"), 6: (0.6, "up"), 10: (0.6, "up"), 12: (0.85, "down"), 14: (0.6, "up")},
         3: {0: (1.0, "down"), 4: (0.8, "down"), 6: (0.6, "up"), 8: (0.85, "down"), 10: (0.6, "up")}}
# A guitar's own bass and chord: step -> (which strings, strength, length in steps; a chick's own is 0). Strings: low
# the root, fifth the other bass note, ~ the root, or the fifth in every other bar of the same chord, chord all of it
PICKED = {
    4: {"Boom-chick": {0: ("low", 1.0, 3), 4: ("chord", 0.75, 0), 8: ("fifth", 0.9, 3), 12: ("chord", 0.75, 0)},
        "Travis": {0: ("low+top", 1.0, 3), 2: ("mid", 0.6, 2), 4: ("fifth", 0.85, 3), 6: ("top", 0.6, 2),
                   8: ("low", 0.9, 3), 10: ("mid", 0.6, 2), 12: ("fifth", 0.85, 3), 14: ("top", 0.6, 2)}},
    3: {"Boom-chick": {0: ("~", 1.0, 3), 4: ("chord", 0.75, 0), 8: ("chord", 0.7, 0)},
        "Travis": {0: ("low+top", 1.0, 3), 2: ("mid", 0.6, 2), 4: ("top", 0.75, 2), 6: ("mid", 0.55, 2),
                   8: ("fifth", 0.8, 3), 10: ("mid", 0.55, 2)}},
}
# Banjo rolls: T the thumb (a high drone, then a low chord note, by turns), I the index finger (the chord's middle
# note), M the middle finger (its top); in four a half bar of sixteenths, in three a bar of eighths
ROLLS = {4: {"Roll": "TIMTIMTM", "Alternating roll": "TITMTITM"},
         3: {"Roll": "T.I.M.T.I.M.", "Alternating roll": "T.I.T.M.T.M."}}


# Bars of five and of seven, put together from those

GROUPS = {3: (3,), 4: (4,), 5: (3, 2), 7: (4, 3)}  # how a bar's beats go together: it leans on the first of each


def _pieces(metre: int) -> list[tuple[int, int, int]]:
    """What a bar is put together from: [the metre that a piece is a bar of, how many sixteenths of it, from which one on it is]."""
    out, at = [], 0
    for beats in GROUPS[metre]:
        out.append((beats if beats > 2 else 4, 4 * beats, at))
        at += 4 * beats
    return out


def _row(rows: dict, metre: int) -> str:
    return "".join(rows[of][:n] for of, n, _ in _pieces(metre))


def _steps(tables: dict, metre: int) -> dict:
    return {at + k: v for of, n, at in _pieces(metre) for k, v in tables[of].items() if k < n}


for _m in (5, 7):
    _by = lambda table, name: {of: table[of][name] for of in (3, 4)}
    DRUMS[_m] = {name: {part: _row({of: DRUMS[of][name].get(part, "." * 4 * of) for of in (3, 4)}, _m) for part in {**DRUMS[4][name], **DRUMS[3][name]}} for name in DRUMS[4]}
    BASS_LINES[_m] = {name: [(at + k, tone, min(long, n - k), v) for of, n, at in _pieces(_m) for k, tone, long, v in BASS_LINES[of][name] if k < n] for name in BASS_LINES[4]}
    STABS[_m], COMPS[_m] = ([_row({3: three, 4: four}, _m) for three, four in zip(table[3], table[4])] for table in (STABS, COMPS))
    CHORD_HITS[_m] = {name: _row(_by(CHORD_HITS, name), _m) for name in CHORD_HITS[4]}
    STRUM[_m] = _steps(STRUM, _m)
    PICKED[_m] = {name: _steps(_by(PICKED, name), _m) for name in PICKED[4]}
# where a waltz has the root in one bar and the fifth in the next, there is room for both in one of these
BASS_LINES[5]["Root–fifth"] = [(0, "R", 12, 1.0), (12, "-5", 8, 0.85)]
BASS_LINES[7]["Root–fifth"] = [(0, "R", 8, 1.0), (8, "-5", 8, 0.85), (16, "R", 12, 0.9)]
PICKED[5]["Boom-chick"] |= {0: ("low", 1.0, 3), 12: ("fifth", 0.9, 3)}
PICKED[7]["Boom-chick"] |= {16: ("low", 0.95, 3)}
ROLLS[5] = {"Roll": "T.I.M.T.I.M.T.M.T.M.", "Alternating roll": "T.I.T.M.T.I.T.M.T.M."}
ROLLS[7] = {"Roll": "T.I.M.T.I.M.T.M.T.I.M.T.I.M.", "Alternating roll": "T.I.T.M.T.I.T.M.T.I.T.M.T.M."}


def hits(pattern: str, k: int) -> float:
    c = pattern[k % len(pattern)]
    return 0.0 if c == "." else int(c) / 9
