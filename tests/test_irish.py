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
    c, notes = play(s, 1.5)
    fiddle = sorted(n[0] for n in notes if n[1] == instr("melody", "Fiddle"))
    guitar = sorted(n for n in notes if n[1] == instr("pad", "Acoustic guitar"))
    beat = 60 / (50 + 100 * s["shape"]["tempo"]) / 2
    when = [beat * (b + x) for b in (0, 1) for x in (0, middle, 2 / 3)]
    assert [t - fiddle[0] for t in fiddle[:6]] == pytest.approx(when, abs=1e-5)
    assert [guitar[i][0] for i in (0, 4, 6, 9, 13, 15)] == pytest.approx(fiddle[:6], abs=1e-5)
    # Two low downstrokes, each followed by a light upstroke and a treble downstroke.
    for i in (0, 9):
        pitches = [n[3] for n in guitar[i:i + 9]]
        assert pitches[:4] == sorted(pitches[:4])
        assert pitches[4] > pitches[5]
        assert pitches[6] < pitches[7] < pitches[8]
    weight = [e["v"] for e in c.events if e["kind"] == "stab"]
    assert weight[0] > weight[3] > weight[2] > weight[1]
    p = perform(s, seed=1, phrases=1, fidelity=1)
    for part, indices in (("melody", range(6)), ("pad", (0, 4, 6, 9, 13, 15))):
        starts = [n["start"] for n in p["notes"] if n["part"] == part]
        assert [starts[i] for i in indices] == pytest.approx(when, abs=1e-5)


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
