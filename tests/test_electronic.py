"""The same tune, seven ways, as the conductor and performance export play it."""

import pytest

from ambient import dance, tunes
from ambient.conductor import bpm
from ambient.perform import perform
from ambient.state import MOODS


@pytest.mark.parametrize("style", dance.STYLES, ids=lambda s: s.NAME)
def test_the_first_pass_keeps_the_line_and_follows_the_chart(style):
    for title in ("Mode Collapse", "Chatbot Psychosis", "Em's Dash"):
        state = MOODS[f"{title}, {style.NAME}"]
        original, arranged = tunes.TUNES[title], tunes.playing(state)
        assert arranged.genre == style.NAME and arranged.metre == 4
        assert bpm(state["shape"]["tempo"]) == pytest.approx(style.bpm)
        assert [n.midi % 12 for n in arranged.melody.melody] == [n.midi % 12 for n in original.melody.melody]
        p = perform(state, seed=1, phrases=1, fidelity=1)
        notes = p["notes"]
        assert len({n["id"] for n in notes}) == len(notes)
        assert {n["part"] for n in notes} == {"drums", "bass", "pad", "melody"}
        melody = [(n["beat"], n["midi"]) for n in notes if n["part"] == "melody"]
        assert melody == [(n.t, n.midi) for n in arranged.melody.melody if n.t < 16]
        chords = {c["id"]: c for c in p["composition"]["chords"]}
        for n in notes:
            if n["part"] == "bass":
                chord = chords[n["chord"]]
                assert n["midi"] % 12 in chord["pitches"]
                # Em's Dash opens with two bars of the same chord. A bass note may ring across them.
                for other in chords.values():
                    if n["beat"] < other["beat"] < n["beat"] + n["beats"]:
                        assert other["pitches"] == chord["pitches"]


def test_each_groove_has_its_own_drums_and_bass():
    def groove(style):
        notes = perform(MOODS["Mode Collapse, " + style.NAME], seed=1, phrases=1)["notes"]
        return tuple(n["id"] for n in notes if n["part"] in ("drums", "bass") and n["beat"] < 8)

    patterns = {s.NAME: groove(s) for s in dance.STYLES}
    assert len(set(patterns.values())) == 7
    for house in ("electro house", "bass house"):
        assert [n for n in patterns[house] if n.endswith(":kick")] == [f"drums:{i}:kick" for i in range(8)]
    assert "drums:1.875:hat" in patterns["trap"]
    assert "drums:7.875:hat" in patterns["trap"]
    assert "drums:1.75:kick" in patterns["UK garage"]


def test_an_unsigned_chart_cannot_opt_into_a_new_band():
    # The Bluegrass preset shares its chords with Solventless Hop in these arrangements.
    assert tunes.playing(MOODS["Bluegrass"]) is None
    assert tunes.playing(MOODS["Solventless Hop, dubstep"]).genre == "dubstep"
    assert MOODS["Trap"]["beat"]["drums"] == "Trap"
    assert MOODS["Mode Collapse, trap"]["beat"]["drums"] == "Trap rolls"
