"""The tunes (tunes/*.json) and the line that plays them (ambient/breaks.py)."""

import copy
import json

import pytest

from ambient import breaks, material, music, tunes
from ambient.breaks import Break, FreeSpan, Note
from ambient.conductor import GRACE_S
from ambient.presets import CREDITS, WHOLE
from ambient.sounds import PATTERNS
from ambient.state import DEFAULT, MOODS, merge

from playing import play
from test_material import SLIDES
from turns import a_few

OWN = ["Chatbot Psychosis", "Cognitive Surrender", "Em's Dash", "Golden Land o' Dreams", "Lando's Wager", "Mode Collapse", "Perplexity Waltz", "Shitposter's Hornpipe", "Solventless Hop"]
FROM_A_DOBRO = {"Big Sciota": ("Traditional, from West Virginia", "tune traditional"), "Down Yonder": ("Composed by L. Wolfe Gilbert, 1921", "tune public domain in the US"),
                "Red Wing": ("Composed by Kerry Mills, 1907", "tune public domain in the US")}
NAMES = sorted(["Cedar Point Reel", *OWN, *FROM_A_DOBRO])
every_tune = a_few("name", NAMES, 4)


def state_of(name, **melody):
    s = copy.deepcopy(MOODS[name])
    s["melody"].update(melody)
    s["evolve"]["rate"] = 0.0
    return s


def a_break(name, pull, seed=1, density=1.0, voice=None):
    s, t = state_of(name), tunes.TUNES[name]
    idiom = breaks.IDIOMS.get(voice or s["layers"]["melody"]["voice"], breaks.ANY)
    chords, scales = tunes.by_beat(s, t)
    return Break(t.in_key(s["key"], idiom), chords, scales, pull, seed, t.k, idiom, density)


def line(br, pass_i=0):
    return [x for j in range(len(br.tune.phrases())) for x in br.phrase(pass_i, j) if isinstance(x, Note)]


def kept(notes, tune):
    """The share of the tune's notes that are there, at their place and pitch class."""
    there = {(round(n.t, 3), n.midi % 12) for n in notes}
    return sum((round(n.t, 3), n.midi % 12) in there for n in tune.melody) / len(tune.melody)


# the files

def test_these_tunes_and_no_others():
    assert sorted(tunes.TUNES) == NAMES


@every_tune
def test_a_tune_is_whole(name):
    t = tunes.TUNES[name]
    assert sum(t.melody.parts) == t.melody.bars
    assert sum(e["beats"] for e in t.loop) == t.melody.beats / t.k  # the chart is as long as the melody
    assert all(0 <= n.t < t.melody.beats and n.dur > 0 for n in t.melody.notes)
    line = t.melody.melody
    assert all(a.t < b.t and a.end <= b.end + 1e-6 for a, b in zip(line, line[1:]))  # one may ring on under the next
    assert all(any(n.t == x.t and n.midi < x.midi for x in line) for n in t.melody.notes if n.how == "double")
    assert {n.how for n in t.melody.notes} <= {"pick", "slide-in", "double", *breaks.LEGATO}
    assert all(b.how != "double" or a.t == b.t for a, b in zip([None, *t.melody.notes], t.melody.notes))  # a double stop comes after its note


@every_tune
def test_its_preset_plays_it_and_says_whose_it_is(name):
    s, t = MOODS[name], tunes.TUNES[name]
    assert name in WHOLE and tunes.playing(s) is t and s["melody"]["style"] == "Tune"
    assert CREDITS[name]["text"] == t.credit and t.credit


def test_no_licence_is_claimed_for_cedar_point_reel():
    t = tunes.TUNES["Cedar Point Reel"]
    assert "Marcel Ardans" in t.credit and "AI model" in t.credit
    assert t.terms is None and t.terms_url is None and t.source.startswith("https://lessonswithmarcel.com/")
    assert CREDITS["Cedar Point Reel"]["terms"] is None


def test_the_authors_own_tunes_say_their_licence():
    for name in OWN:
        assert tunes.TUNES[name].terms == "CC BY 4.0" and tunes.TUNES[name].credit == "Composed by Sage Ross"


def test_what_was_transcribed_says_who_made_it_and_from_whose_playing():
    """And under what terms each of the two is: the tune, which is not the author's to give, and the transcription, which is."""
    for name, (by, terms) in FROM_A_DOBRO.items():
        t = tunes.TUNES[name]
        assert t.credit == f"{by}; transcribed from Sage Ross's dobro playing" and t.terms == f"{terms}, transcription CC0 1.0"
        assert t.terms_url == "https://creativecommons.org/publicdomain/zero/1.0/"
        assert MOODS[name]["layers"]["melody"]["voice"] == "Dobro"


def test_a_file_says_how_each_note_is_played(tmp_path):
    """Its slides, hammer-ons and double stops are the player's, kept while their notes are the tune's."""
    (tmp_path / "slides.json").write_text(json.dumps({
        "name": "Slides", "credit": "made for the tests", "key": "A", "scale": "major", "metre": 4, "in_two": True, "bpm": 85, "swing": 0.1, "parts": SLIDES["parts"],
        "chart": [SLIDES["chords"]], "pickup": [], "melody": SLIDES["notes"]}))
    t = tunes._read(tmp_path / "slides.json")
    ways = [n.how for n in t.melody.notes]
    assert {w: ways.count(w) for w in set(ways)} == {"pick": 88, "slide": 14, "slide-in": 8, "hammer": 6, "double": 8}
    assert sorted((n.t, n.midi, n.how, n.bend) for n in t.melody.notes) == sorted((n.t, n.midi, n.how, n.bend) for n in material.read(SLIDES).melody.notes)
    s = merge(state_of("Cognitive Surrender"), {"key": "A", "scale": "major"})
    s["harmony"]["loop"] = t.loop
    chords, scales = tunes.by_beat(s, t)
    changed = [n for seed in range(12) for n in line(Break(t.in_key("A", breaks.IDIOMS["Dobro"]), chords, scales, 0.5, seed, t.k, breaks.IDIOMS["Dobro"], 1.0))
               if n.by in ("substitute", "anticipate", "passing")]
    assert changed and all(n.how not in breaks.LEGATO for n in changed)  # another note cannot be slid to from the last


# the line

@every_tune
def test_as_written_it_is_the_tune(name):
    for seed in range(5):
        for density in (0.5, 1.0, 1.5):
            br = a_break(name, 1.0, seed, density)
            assert line(br) == br.tune.notes


@every_tune
def test_the_pull_says_how_much_of_it_is_kept(name):
    shares = []
    for pull in (1.0, 0.75, 0.5, 0.25):
        got = [kept(line(br), br.tune) for br in (a_break(name, pull, seed) for seed in range(12))]
        shares.append(sum(got) / len(got))
    assert shares[0] == 1.0 and shares == sorted(shares, reverse=True) and shares[3] < 0.6


@every_tune
def test_in_the_middle_its_phrases_land_where_the_tunes_do(name):
    landed = []
    for seed in range(12):
        br = a_break(name, 0.5, seed)
        there = {(round(n.t, 3), n.midi % 12) for n in line(br)}
        for j in range(len(br.tune.phrases())):
            arr = br.tune.arrival(j)
            landed.append((round(arr.t, 3), arr.midi % 12) in there)
            assert not any(s.t0 <= arr.t < s.t1 for s in br.phrase(0, j) if isinstance(s, FreeSpan))
    assert sum(landed) / len(landed) > 0.85


@every_tune
def test_it_has_its_own_dice(name):
    assert line(a_break(name, 0.5, 4)) == line(a_break(name, 0.5, 4)) != line(a_break(name, 0.5, 5))


@every_tune
def test_it_stays_on_the_instrument(name):
    for voice in ("Fiddle", "Banjo", "Dobro", "Acoustic guitar", "Harmonica"):
        idiom = breaks.IDIOMS.get(voice, breaks.ANY)
        for pull in (1.0, 0.5):
            notes = line(a_break(name, pull, voice=voice))
            outside = [n.midi for n in notes if not idiom.lo <= n.midi <= idiom.hi]
            assert not outside, (voice, pull, outside)


@every_tune
def test_the_density_thins_it_and_fills_it(name):
    counts = {d: sum(len(line(a_break(name, 0.6, seed, d))) for seed in range(8)) for d in (0.5, 1.0, 1.5)}
    assert counts[0.5] < 0.75 * counts[1.0] and counts[1.5] >= counts[1.0]


@every_tune
def test_the_conductor_plays_it_as_written_the_first_time_through(name):
    """Each note of the tune, at its beat, in its pitch, with nothing between."""
    s, t = state_of(name, pull=1.0), tunes.TUNES[name]
    s["shape"]["swing"] = 0.0
    from ambient.sounds import instr
    lead = instr("melody", s["layers"]["melody"]["voice"])
    beat = 60 / (50 + 100 * s["shape"]["tempo"]) / t.k  # one of the tune's
    c, notes = play(s, t.melody.beats * beat + 1)
    end = 0.1 + t.melody.beats * beat - 1e-6
    got = [n for n in notes if int(n[1]) == lead and n[0] < end and n[2] != GRACE_S * 1.2]  # a slide in begins with one
    want = c.breaker.tune.notes
    assert len(got) == len(want)
    # Compare against the chosen tuning. A chromatic root in just intonation can be more than
    # 30 cents from the piano, as in the third part of Chatbot Psychosis.
    chords, _ = tunes.by_beat(s, t, grain=2)
    for g, w in zip(got, want):
        assert g[0] == pytest.approx(0.1 + w.t * beat, abs=0.03), (name, w)
        pitches = music.resolve_pitches(s["key"], s["tones"], list(chords[int(w.t * 2)]), s["adaptive"])
        assert g[3] == pytest.approx(music.freq(w.midi, s["key"], pitches))


@pytest.mark.parametrize("pull", [1.0, 0.15])
def test_a_backing_bar_can_have_the_end_of_one_phrase_and_the_start_of_another(pull):
    br = a_break("Golden Land o' Dreams", pull)
    want = line(br)
    for j in range(len(br.tune.phrases())):
        start, end = br.tune.span(j)
        for span in br.phrase(0, j):
            if isinstance(span, FreeSpan):
                assert start <= span.t0 < span.t1 <= end
    for bar in range(br.tune.bars // br.k):
        br.plan_bar(0, bar, bar * 16, {})
    assert [n[-1] for step in sorted(br.plan) for n in br.plan[step]] == want


@every_tune
def test_the_band_is_the_same_whatever_the_line_plays(name):
    from ambient.sounds import instr
    bands = []
    for pull, seed in ((1.0, 1), (0.5, 1), (0.5, 2), (0.2, 3)):
        s = state_of(name, pull=pull)
        lead = instr("melody", s["layers"]["melody"]["voice"])
        _, notes = play(s, 20, break_seed=seed)
        bands.append([n for n in notes if abs(int(n[1])) != lead])
    assert bands[0] and all(b == bands[0] for b in bands)


def test_the_tune_line_away_from_a_tune_is_a_free_line():
    s = merge(DEFAULT, {"melody": {"style": "Tune", "pull": 0.8}, "harmony": {"style": "Loop", "loop": [1, 4, 5, 1]}})
    c, notes = play(s, 20)
    assert c.breaker is None and notes


# three beats to the bar

def in_three(**beat):
    return merge(DEFAULT, {"key": "G", "scale": "major", "shape": {"tempo": 0.5, "swing": 0.0, "notes": 0.6},
                           "harmony": {"style": "Loop", "loop": [1, 4, 5, 1], "metre": 3, "rhythm": 1.0}, "beat": beat})


@pytest.mark.parametrize("part, pattern", [(p, x) for p in ("drums", "bass", "chords", "pulse") for x in PATTERNS[p] if x != "Off"])
def test_every_pattern_plays_in_three(part, pattern):
    """It sounds, and nothing it is made of lies outside the bar's twelve sixteenths."""
    c, notes = play(in_three(**{part: pattern}), 24)
    steps = [e["k"] for e in c.events if e["kind"] == "step"]
    assert notes and set(steps) <= set(range(12)) and 11 in steps


def test_the_chords_of_three_change_on_the_bar():
    c, _ = play(in_three(), 24)
    changes = [e["t"] - 0.1 for e in c.events if e["kind"] == "chord"]
    bar = 3 * 60 / 100
    assert len(changes) > 8 and all(abs(t / bar - round(t / bar)) < 1e-6 for t in changes)


def test_a_chord_says_where_in_the_form_it_is():
    """So that a picture can go with the tune: which bar this is, of how many; and nothing where there is no form."""
    form = lambda name, seconds: [e["form"] for e in play(MOODS[name], seconds)[0].events if e["kind"] == "chord"]
    assert form("Down Yonder", 3)[0] == (0, 20) and form("Down Yonder", 42)[-2:] == [(0, 20), (1, 20)]  # and round again, after 40 s
    assert set(form("Dawn", 10)) == {None}
