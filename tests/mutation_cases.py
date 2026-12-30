"""Small invented lines with the expected result written out. The muted worker suite uses these too."""

import json


def even(*pitches, start=0, beats=1):
    return [[start + i * beats, beats, p] for i, p in enumerate(pitches)]


def ids(*beats):
    return {"ids": [str(t) for t in beats]}


PAIR = even(60, 64)
THREE = even(60, 62, 64)
FOUR = even(60, 62, 64, 65)
HOLD = [[0, 2, 60]]
MODEL = [[0, 0.5, 60], [1, 1, 62]]
ANSWER = [[2, 1, 65], [3, 1, 67]]
PHRASES = [{"beat": 0, "repeats": None}, {"beat": 4, "repeats": 0}]
REPEATS = FOUR + even(60, 63, 64, 65, start=4)
BOUNDARY = even(60, 62, 64, 65, 67, 69, 71, 72, beats=2)
ASYMMETRIC = [[0, 0.5, 60], [1, 1.5, 62], [3, 1, 64]]
TRIPLETS = [[0, 0.333333, 60], [0.333333, 0.333334, 62], [0.666667, 0.333333, 64]]
BINARY = [[0, 0.5, 60], [0.5, 0.25, 62], [0.75, 0.25, 64]]


def example(move, before, after, site, refused, *, donor=None, form=None, **params):
    tune = {"key": "C", "chords": "C | C", "credit": {"text": "A test line", "terms": "test"}, "notes": before, **(form or {})}
    ask = {"seed": 5, "move": move, "site": site, "params": params, "repeats": "one", "arrivals": False}
    if donor:
        ask["donor"] = donor
    return move, tune, ask, after, {**ask, **refused}


ONE = {"site": ids(0)}
TWO = {"site": ids(0, 1)}
FIRST = {"protect": {"notes": ["0"]}}
LAST = {"protect": {"notes": ["1"]}}
CASES = [
    example("diatonic", PAIR, even(62, 64), ids(0), {"protect": {"range": [60, 60]}}, direction=1),
    example("chromatic", PAIR, even(59, 64), ids(0), {"protect": {"chords": ["0"]}}, direction=-1),
    example("chord", THREE, PAIR + [[2, 1, 64]], ids(1), {"protect": {"chords": True}}, direction=1),
    example("interval", PAIR, even(60, 66), ids(0, 1), {"params": {"mode": "contract", "amount": 4}}, mode="expand", amount=2),
    example("turn", THREE, even(60, 62, 60), ids(0, 1, 2), {"params": {"index": 3}}, index=2),
    example("octave", THREE, even(48, 50, 64), ids(0, 1), {"protect": {"range": [49, 76]}}, direction=-1),
    example("transpose", THREE, even(62, 64, 65), ids(0, 1, 2), ONE, units="degrees", direction=1, amount=1),
    example("invert", THREE, even(64, 62, 60), ids(0, 1, 2), ONE, units="semitones", pivot=62),
    example("exchange", THREE, even(64, 62, 60), ids(0, 2), ONE),
    example("repeat", PAIR, even(60, 60), ids(0, 1), {"params": {"mode": "break"}}, mode="repeat"),
    example("anticipate", PAIR, [[0, 0.5, 60], [0.5, 1.5, 64]], ids(1), FIRST, amount=0.5),
    example("delay", PAIR, [[0, 1.5, 60], [1.5, 0.5, 64]], ids(1), ONE, mode="hold", amount=0.5),
    example("pair", PAIR, [[0, 1.5, 60], [1.5, 0.5, 64]], ids(0, 1), ONE, mode="long-short"),
    example("displace", MODEL, [[0.5, 0.5, 60], [1.5, 1, 62]], ids(0, 1),
            {"params": {"direction": -1, "amount": 0.5}}, direction=1, amount=0.5),
    example("augment", MODEL, [[0, 1, 60], [2, 2, 62]], ids(0, 1), {"params": {"factor": 5}}, anchor="start", factor=2),
    example("diminish", MODEL, [[0, 0.25, 60], [0.5, 0.5, 62]], ids(0, 1),
            {"params": {"mode": "hold", "factor": 0.5}}, anchor="start", factor=0.5, mode="rest"),
    example("regroup", [[0, 1, 60], [1, 1, 62], [2, 0.75, 64], [3, 1, 65], [4, 1, 67], [5, 1, 69]],
            [[0, 1, 60], [1, 0.75, 62], [2, 1, 64], [3, 0.75, 65], [4, 1, 67], [5, 1, 69]],
            ids(0, 1, 2, 3, 4, 5), {"params": {"group": 6}}, group=2, amount=0.25),
    example("subdivision", BINARY, TRIPLETS, ids(0, 0.5, 0.75), {"params": {"mode": "straight"}}, mode="triplet"),
    example("rest", HOLD, [[0, 1.5, 60]], ids(0), {"params": {"amount": 2}}, amount=0.5),
    example("hold", MODEL, even(60, 62), ids(0), {"params": {"amount": 1}}, amount=0.5),
    example("rhythm", MODEL + ANSWER, MODEL + [[2, 0.5, 65], [3, 1, 67]], ids(2, 3),
            {"donor": ids(1, 2)}, donor=ids(0, 1), mode="borrow"),
    example("split", HOLD, even(60, 60), ids(0), {"protect": {"count": True}}, count=2),
    example("merge", even(60, 60, 64), [[0, 2, 60], [2, 1, 64]], ids(0, 1), {"site": ids(1, 2)}),
    example("fill", [[0, 2, 60], [2, 1, 64]], THREE, ids(0, 2), {"protect": {"count": True}}),
    example("simplify", FOUR, [[0, 2, 60], [2, 1, 64], [3, 1, 65]], ids(0, 1, 2), TWO),
    example("neighbour", [[0, 3, 60]], even(60, 62, 60), ids(0), {"params": {"mode": "remove"}}, mode="add", direction=1),
    example("pickup", PAIR, [[-0.5, 0.5, 59], *PAIR], ids(0), {"params": {"mode": "remove"}}, mode="add", direction=1, amount=0.5),
    example("elide", THREE, [[0, 2, 60], [2, 1, 64]], ids(1), ONE, mode="previous"),
    example("arpeggiate", [[0, 3, 60], [3, 1, 62]], even(60, 64, 67, 62), ids(0), {"site": ids(3)}, mode="add", direction=1),
    example("space", FOUR, FOUR[2:], ids(0, 1), {"site": ids(0, 1, 2, 3)}, mode="leave"),
    example("route", even(60, 67, 69, 65), FOUR, ids(0, 1, 2, 3), TWO, mode="steps"),
    example("sequence", MODEL + ANSWER, MODEL + [[2, 0.5, 62], [3, 1, 64]], ids(2, 3),
            {"donor": ids(0)}, donor=ids(0, 1), units="semitones", amount=2, direction=1),
    example("borrow", MODEL + ANSWER, MODEL + [[2, 0.5, 60], [3, 1, 62]], ids(2, 3), {"donor": ids(0)}, donor=ids(0, 1), mode="both"),
    example("extend", [[0, 1, 60], [1, 2, 62], [3, 1, 65]], FOUR, ids(0, 1), ONE, mode="both"),
    example("truncate", FOUR, [[0, 1, 60], [1, 3, 62]], ids(0, 1, 2, 3), {"params": {"index": 4}}, mode="ring", index=2),
    example("cadence", PAIR, even(60, 67), ids(1), {"arrivals": True}, direction=1),
    example("approach", THREE, even(67, 65, 64), ids(0, 1, 2), TWO, mode="above"),
    example("resemble", REPEATS, FOUR + even(60, 62, 64, 65, start=4), ids(4, 5), {"repeats": "linked"},
            donor=ids(0, 1), mode="closer", form={"phrases": PHRASES}),
    example("boundary", BOUNDARY, BOUNDARY[:5] + [[10, 1.75, 69], *BOUNDARY[6:]], {"phrase": 0},
            {"site": {"phrase": 1}}, direction=1, form={"chords": "C | C | C | C", "phrases": [2, 2]}),
    example("reverse", ASYMMETRIC, [[0, 1, 64], [1.5, 1.5, 62], [3.5, 0.5, 60]], ids(0, 1, 3), ONE, mode="both"),
]


def weighted(ask):
    return {**{k: v for k, v in ask.items() if k not in ("move", "params")}, "weights": {ask["move"]: 1}}


if __name__ == "__main__":
    print(json.dumps([[tune, ask, weighted(ask), declined] for _, tune, ask, _, declined in CASES]))
