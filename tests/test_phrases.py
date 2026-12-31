"""Phrases as single notes, for other pages (ambient/score.py), asked for as a page asks (ambient/compose.py)."""

import copy

import pytest

from test_compose import ROOT, ask, every_preset  # it says where `ambient` is

from ambient import asked, samples, score, tunes
from ambient.presets import CREDITS
from ambient.sounds import LAYERS, instr
from ambient.state import MOODS
from playing import play
from turns import a_few

BAND = list(score.PARTS)
VOICES = {v["name"]: v for v in score.VOICES.values()}
every_tune = a_few("name", tunes.TUNES, 3)


def joined(state, count, **options):
    """The first phrases, one after another: their notes, from the top; and where each begins, and where the last ends."""
    events, starts = [], [0.0]
    for i in range(count):
        p = ask("phrase", state, index=i, **options)
        events += [{**e, "start": e["start"] + starts[-1]} for e in p["events"]]
        starts.append(starts[-1] + p["duration"])
    return events, starts


def phrases(name) -> int:
    return len(tunes.TUNES[name].melody.phrases())


def of(events, part):
    return [e for e in events if e["why"]["part"] == part]


# the synth's own music

@pytest.mark.parametrize("recordings", [False, True])
@every_tune
def test_one_after_another_they_are_what_the_synth_plays(name, recordings, monkeypatch):
    """Twice through, the line as written: its notes, the chords' and the rhythm's, as the synth sends them to Csound."""
    s = copy.deepcopy(MOODS[name])
    s["melody"]["pull"] = 1.0
    events, starts = joined(s, 2 * phrases(name), seed=1, parts=BAND, recordings=recordings)
    # Compare single notes on both sides. A live band's recorded mandolin chop is a whole chord
    # triggered by one key. Its pitches and timing have their own test in test_genres.py.
    if recordings and ("pad", s["layers"]["pad"]["voice"]) in samples.CHOPS:
        monkeypatch.setattr(score.Conductor, "bands", False)
    with score.recorded(samples.SAMPLES if recordings else ()):
        sent = [(at - 0.1, int(abs(i)), p) for at, i, _, *p in play(s, starts[-1] + 1)[1] if i > 0]
        strung = samples.strung("melody", s["layers"]["melody"]["voice"])
        guitar = samples.sampled("pad", s["layers"]["pad"]["voice"])
        number = {part: instr(part, s["layers"][part]["voice"]) for part in ("melody", "pad", "pulse")}
    level = {"melody": 0, "pad": None, "pulse": 1}  # two parts may play one instrument: they send it different values
    for part in number:
        if strung and part == "melody":  # by string: a slide or a hammer arrives when its glide ends
            theirs = [(at + (0 if p[3] else p[4]), *p[:2]) for at, i, p in sent if i == strung[0]]
        elif part == "pad" and guitar and s["beat"]["chords"] == "Irish strum":
            # The live strum gives each recorded string its own pan as well as a layer.
            theirs = [(at, *p[:2]) for at, i, p in sent if i == samples.SAID + samples.INDEX[guitar] and int(p[2]) == 2]
        else:
            theirs = [(at, *p[:2]) for at, i, p in sent if i == number[part] and (len(p) == 4 if part == "pad" else len(p) == 3 and p[2] == level[part])]
        ours = [(e["start"], e["frequency"], e["gain"]) for e in of(events, part) if not (strung and e["why"].get("how") == "grace")]
        graces = [n for n in theirs if any(abs(n[0] + 0.06 - at) < 1e-4 for at in starts)]  # into a phrase's first note: left out
        ours, theirs = sorted(ours), sorted(n for n in theirs if n not in graces and n[0] < starts[-1] - 1e-4)
        assert len(ours) == len(theirs), part
        assert all(abs(a[0] - b[0]) < 1e-4 and abs(a[1] - b[1]) < 1e-5 for a, b in zip(ours, theirs)), part
        louder = [a[2] / b[2] for a, b in zip(ours, theirs)]
        assert not louder or max(louder) < 1.0001 * min(louder), part


@every_tune
def test_at_fidelity_1_a_phrase_is_the_tune_as_written(name):
    """Whatever the density."""
    s = ask("preset", name)
    t = ask("tune", s)
    for i, p in enumerate(t["phrases"]):
        written = sorted((n["beat"], n["midi"], n["beats"]) for n in t["notes"] if p["beat"] <= n["beat"] < p["beat"] + p["beats"])
        for density in (0, 0.5, 1):
            found = ask("phrase", s, seed=i, index=i, fidelity=1, density=density, recordings=False)
            assert (found["pass"], found["phrase"], found["departure"], found["tune"], found["credit"]) == (0, i, 0, name, t["credit"])
            assert {k: found[k] for k in ("bars", "beats", "duration")} == {k: p[k] for k in ("bars", "beats", "duration")}
            line = [e["why"] for e in found["events"] if e["why"]["how"] != "grace"]
            assert {n["by"] for n in line} == {"tune"}
            assert [pytest.approx(n, abs=1e-4) for n in written] == sorted((n["beat"], n["midi"], n["beats"]) for n in line)


@pytest.mark.parametrize("name", [n for n in MOODS if n not in tunes.TUNES and n not in tunes.ARRANGED and MOODS[n]["melody"]["style"] != "Scattered"])
def test_a_line_of_its_own_goes_on_from_phrase_to_phrase(name):
    """As one that plays through: the same harmony under it, the same motifs."""
    s = ask("preset", name)
    s["layers"]["melody"]["voice"] = "Vibes"  # the dobro's slides are thrown anew in each phrase
    events, starts = joined(s, 5, seed=4, parts=["melody", "bass"])
    through = score.Band(asked.whole_state(s), "4")
    through.playing = True
    n = through.steps_in_bar()
    for i in range(round(starts[-1] / (n * through.step_s()))):
        for k in range(n):
            through.do_step(score.START + (i * n + k) * through.step_s(), k)
    held = s["beat"]["bass"] == "Held"  # struck again where a phrase begins
    for part in ("melody",) if held else ("melody", "bass"):
        ours, theirs = (sorted((round(e["start"], 3), round(e["frequency"], 3)) for e in of(some, part)) for some in (events, through.score))
        assert len(ours) == len(theirs) > 0 and all(pytest.approx(a, abs=2e-3) == b for a, b in zip(ours, theirs))


# what it depends on

def test_a_call_has_one_answer_and_leaves_what_it_was_given():
    s = ask("preset", "Solventless Hop")
    before, options = copy.deepcopy(s), dict(seed="x", index=6, fidelity=0.4, density=0.7, parts=BAND)
    first = ask("phrase", s, **options)
    for other in ({"seed": "y"}, {"index": 5}, {"fidelity": 0.9}, {"density": 0.2}, {"recordings": False}, {"parts": ["bass"]}):
        assert ask("phrase", s, **{**options, **other})["events"] != first["events"], other
    assert ask("phrase", s, **options) == first and s == before
    own = {**s, "melody": {**s["melody"], "pull": 0.4, "density": 0.7}}  # as the state's own settings
    assert ask("phrase", own, seed="x", index=6, parts=BAND) == first
    assert ask("phrase", s, seed=3.0) == ask("phrase", s, seed=3) == ask("phrase", s, seed="3") == ask("phrase", s, seed=3, index=0, parts=["melody"])


@every_preset
def test_the_band_is_the_same_whatever_the_line_does(name):
    s = ask("preset", name)
    whole = ask("phrase", s, seed=2, index=2, parts=BAND)
    for part in BAND:
        assert ask("phrase", s, seed=2, index=2, parts=[part])["events"] == of(whole["events"], part)
    if name in tunes.TUNES:
        for how in ({"fidelity": 0}, {"fidelity": 1}, {"fidelity": 0.5, "density": 0.1}, {"density": 1}):
            other = ask("phrase", s, seed=2, index=2, parts=BAND, **how)
            assert all(of(other["events"], part) == of(whole["events"], part) for part in BAND if part != "melody")


def test_the_same_note_in_two_versions_has_the_same_values():
    """So it has the same samples: what the versions share cancels when one is turned over."""
    s = ask("preset", "Cedar Point Reel")
    written, varied = (ask("phrase", s, seed=1, index=4, fidelity=f)["events"] for f in (1, 0.6))
    shared = [e for e in varied if e in written]
    assert 5 < len(shared) < len(written) and all(e["why"]["by"] == "tune" for e in shared)


# the line's two settings

@every_tune
def test_the_fidelity_is_how_much_of_the_tune_is_kept(name):
    s, kept = ask("preset", name), []
    for fidelity in (0, 0.3, 0.6, 0.9, 1):
        line = joined(s, phrases(name), seed=1, fidelity=fidelity, recordings=False)[0]
        kept.append(sum(e["why"]["by"] == "tune" for e in line) / len(line))
    assert kept == sorted(kept) and kept[0] == 0 and kept[-1] == 1


@every_tune
def test_the_density_is_how_many_notes_there_are(name):
    """From about a quarter of them to twice as many, or to running eighths."""
    s = ask("preset", name)
    counts = [len(joined(s, phrases(name), seed=1, fidelity=0.7, density=d, recordings=False)[0]) for d in (0, 0.25, 0.5, 0.75, 1)]
    assert counts == sorted(counts) and counts[0] < 0.35 * counts[2] and counts[1] < 0.7 * counts[2] < counts[2] < counts[4]


def test_it_goes_a_little_further_each_time():
    s = ask("preset", "Solventless Hop")
    departures = [ask("phrase", s, seed=1, index=i, fidelity=0.5)["departure"] for i in range(20)]
    assert departures[:8] == [0.5, 0.7, 0.5, 0.5, 0.6, 0.8, 0.6, 0.6]  # the second plays the first again
    assert departures[12:16] == departures[16:] == [0.8, 0.97, 0.8, 0.8]
    assert ask("phrase", s, seed=1, index=10 ** 9)["pass"] == 250_000_000


# its notes, and what is said of them

@pytest.mark.parametrize("recordings", [False, True])
@every_preset
def test_its_notes_can_be_asked_for_as_they_are(name, recordings):
    """web/notes.js takes each (`check`), and is told which recordings to have."""
    s = ask("preset", name)
    for i in range(4):
        p = ask("phrase", s, seed=i, index=i, parts=BAND, recordings=recordings)
        assert p["events"] and p["events"] == sorted(p["events"], key=lambda e: e["start"])
        for e in p["events"]:
            v = VOICES[e["voice"]]
            assert set(e) - {"frequency", "attack", "release"} == {"voice", "start", "duration", "gain", "pan", "brightness", "motion", "seed", "why"}
            assert ("frequency" in e or v["kind"] in ("drum", "texture")) and v.get("low", 16) <= e.get("frequency", 440) <= 12000
            assert 0 <= e["start"] < p["duration"] + 0.1 and 0.01 <= e["duration"] <= 3600 and 0 < e["gain"] < 2
            assert all(0.001 <= e.get(k, 1) <= 60 for k in ("attack", "release")) and e["seed"] in range(1, 10 ** 9 + 1)
        assert p["voices"] == [n for n in VOICES if "recording" in VOICES[n] and n in {e["voice"] for e in p["events"]}]
        assert recordings or not p["voices"]
    assert not samples.LOADED  # as it was


@every_tune
def test_the_page_says_what_every_reason_is(name):
    """All that can stand in a note's `why` is in the README."""
    said = (ROOT / "README.md").read_text(encoding="utf-8")
    for fidelity, density in ((0.8, 0.5), (0.5, 0), (0.5, 1), (0, 0.5)):
        for e in joined(ask("preset", name), phrases(name), seed=1, fidelity=fidelity, density=density, parts=BAND)[0]:
            for k, v in e["why"].items():
                assert f"`{k}`" in said and (k not in ("part", "by", "how", "form") or f"`{v}`" in said), (k, v)


def test_a_state_that_plays_no_tune_has_phrases_too():
    for name in MOODS:
        if name in tunes.TUNES or name in tunes.ARRANGED:
            continue
        p = ask("phrase", ask("preset", name), seed=1, index=3)
        assert {p[k] for k in ("pass", "phrase", "fidelity", "density", "departure", "tune")} == {None}
        assert p["credit"] == CREDITS.get(name)  # of its chords
        assert p["bars"] in (1, 2, 4, 8) and {e["why"]["by"] for e in p["events"]} <= {"free"}
        assert MOODS[name]["melody"]["style"] != "Scattered" or p["bars"] == 4


def test_every_voice_of_every_part_has_its_level():
    """tools/level_parts.py measures them."""
    for part, names in LAYERS.items():
        numbers = {number for number, *_ in names.values()} | {
            samples.INDEX[samples.VOICES[(part, name)][0]] + (samples.BASS if part == "bass" else samples.STRUCK) for name in names if (part, name) in samples.VOICES}
        if part == "drums":
            numbers = {n for n, v in score.VOICES.items() if v["kind"] == "drum"}
        assert {score.VOICES[n]["name"] for n in numbers} == set(score.BALANCE[part])
