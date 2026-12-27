"""What changes while a note sounds (ambient/curves.py). That it is the same in the browser: tests/notes.cjs."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ambient.curves import note_at, points, values  # noqa: E402

NOTE = {"frequency": [[0, 220], [0.5, 440], [0.5, 330], [1, 330]], "gain": [[0.2, 1], [0.6, 0]], "brightness": 0.3}


def test_between_two_points_it_goes_evenly_and_the_pitch_by_equal_intervals():
    assert [round(note_at(NOTE, t)["frequency"], 4) for t in (0, 0.25, 0.4999999, 0.5, 0.9, 5)] == [220, 311.127, 439.9999, 330, 330, 330]
    assert [round(note_at(NOTE, t)["gain"], 6) for t in (0, 0.2, 0.3, 0.6, 2)] == [1, 1, 0.75, 0, 0]
    assert note_at(NOTE, 3)["brightness"] == 0.3 and note_at({"frequency": 100}, 1) == {"frequency": 100, "gain": 1, "brightness": 0.5}


def test_a_vibrato_begins_grows_and_ends_at_the_pitch():
    n = {"frequency": 440, "vibrato": {"depth": 1, "rate": 5, "from": 0.1, "over": 0.4, "until": 0.77}}
    half_steps = lambda t: round(12 * __import__("math").log2(note_at(n, t)["frequency"] / 440), 6)
    assert [half_steps(t) for t in (0, 0.1, 0.15, 0.2, 0.25, 0.55, 0.65, 0.7, 0.75)] == [0, 0, 0.125, 0, -0.375, 1, -1, 0, 0]
    assert values(n) == [0, 0, 0, 1, 1, 5, 0.1, 0.4, 0.7]
    both = {**n, "vibrato": [n["vibrato"], {"depth": 0.5, "rate": 2, "from": 1}]}
    assert note_at(both, 0.55) == note_at(n, 0.55) and note_at(both, 1.125)["frequency"] > 450


def test_what_an_instrument_is_told():
    assert values({"frequency": 440}) == [0, 0, 0, 0] == values({"frequency": [[0.3, 440]], "gain": [[0, 1], [1, 1]]})
    assert values(NOTE) == [4, 2, 0, 0, 0, 0, 0.5, 12, 0.5, 7.019550009, 1, 7.019550009, 0.2, 1, 0.6, 0]
    assert points({"gain": [[0, 1], [0, 2], [1, 3]]}, "gain") == [[0, 2], [1, 3]]  # of two at its beginning the later
