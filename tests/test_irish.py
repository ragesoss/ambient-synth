"""The jig as played on the page and by the performance editor."""

import pytest

from ambient import samples, tunes
from ambient.perform import perform
from ambient.sounds import instr
from ambient.state import MOODS, merge
from playing import play


@pytest.mark.parametrize("name", ["Em's Dash", "Em's Dash, Irish traditional"])
@pytest.mark.parametrize("swing, middle", [(0, 1 / 3), (0.75, 5 / 12)])
def test_fiddle_and_guitar_share_the_lilt(name, swing, middle, monkeypatch):
    monkeypatch.setattr(samples, "LOADED", set())
    s = merge(MOODS[name], {"shape": {"swing": swing}, "melody": {"pull": 1}})
    c, notes = play(s, 4)
    fiddle = sorted(n[0] for n in notes if n[1] == instr("melody", "Fiddle"))
    guitar = sorted(n for n in notes if n[1] == instr("pad", "Acoustic guitar"))
    beat = 60 / (50 + 100 * s["shape"]["tempo"]) / 2
    when = [beat * (b + x) for b in (0, 1) for x in (0, middle, 2 / 3)]
    assert [t - fiddle[0] for t in fiddle[:6]] == pytest.approx(when, abs=1e-5)
    # In bar one let four ring through five. In bar two the up-down-up
    # starts on the fiddle's second eighth and leads straight into four.
    gap = (1 - middle) / 3
    strokes = [when[i] for i in (0, 1, 2, 3, 5)] + [2 * beat]
    strokes += [(2 + middle + i * gap) * beat for i in range(4)]
    starts = (0, 4, 6, 9, 15, 18, 22, 24, 26, 28)
    assert [guitar[i][0] - fiddle[0] for i in starts] == pytest.approx(strokes, abs=1e-5)
    assert [guitar[i][3] > guitar[i + 1][3] for i in (22, 24, 26)] == [True, False, True]
    assert guitar[18][0] + guitar[18][2] > guitar[26][0]  # low E still ringing
    p = perform(s, seed=1, phrases=1, fidelity=1)
    for part, indices, expected in (("melody", range(6), when), ("pad", starts, strokes)):
        played = [n["start"] for n in p["notes"] if n["part"] == part]
        assert [played[i] for i in indices] == pytest.approx(expected, abs=1e-5)
    # The strongest stroke moves from one to four to three and back.
    bars = [[] for _ in range(4)]
    for e in c.events:
        if e["kind"] == "stab":
            bar, at = divmod(round((e["t"] - fiddle[0]) / beat, 3), 2)
            if bar < len(bars):
                bars[int(bar)].append((e["v"], round(3 * at) + 1))
    assert [max(bar)[1] for bar in bars] == [1, 4, 3, 1]


def test_a_cut_leaves_the_next_note_in_place():
    name = "Em's Dash, Irish traditional"
    c, _ = play(merge(MOODS[name], {"melody": {"pull": 0}}), 1)
    # The lowest B in the guitar score is below the fiddle's open G.
    line = [(n.t, n.midi + 12) for n in tunes.TUNES["Em's Dash"].melody.notes]
    first, again = (c.band.lines(i)[0] for i in (0, 1))
    assert [(n.t, n.midi) for n in first] == line
    assert len(again) > len(first)
    assert [(n.t, n.midi) for n in again if n.quick != 1] == line
    assert all(a.t + a.dur <= b.t + 1e-5 for a, b in zip(again, again[1:]))
