"""The sound without a browser (ambient/offline). Needs NumPy and the program csound; else it is passed over."""

import json
import shutil
import subprocess
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest  # noqa: E402

np = pytest.importorskip("numpy")
if not shutil.which("csound"):
    pytest.skip("needs csound", allow_module_level=True)

from test_material import BAND, SLIDES  # noqa: E402

from ambient.compare import BY_CHANCE  # noqa: E402
from ambient.curves import note_at  # noqa: E402
from ambient.offline import line, play, render, voices  # noqa: E402
from ambient.perform import compare, perform, vary  # noqa: E402
from ambient.state import MOODS, Invalid, merge  # noqa: E402
from ambient.voices import EVEN, fades, swell  # noqa: E402
from turns import a_few  # noqa: E402


@a_few("name", ["Solventless Hop", "Cognitive Surrender", "Techno"], 1)
def test_only_the_samples_that_it_says_are_different(name):
    one = perform(MOODS[name], seed=1, phrases=1)
    sound = render(one, stems=True)
    assert np.array_equal(sound["mix"], render(json.loads(json.dumps(one)))["mix"]) and 0.05 < np.abs(sound["mix"]).max() < 1
    assert np.array_equal(sound["mix"], sum(sound["stems"].values())) and list(sound["stems"]) == [p for p in ("melody", "pad", "bass", "pulse", "drums", "texture") if p in one["musicians"]]
    note = next(n for n in one["notes"] if n["part"] == "melody" and n["beat"] >= 4)
    for x in ({"omit": note["id"]}, {"change": note["id"], "gain": note["gain"] / 2}, {"insert": {"part": "melody", "midi": note["midi"], "beat": 2.25, "beats": 0.25}}):
        other = vary(one, interventions=x)
        differ = np.flatnonzero((render(other, duration=len(sound["mix"]) / 48000)["mix"] != sound["mix"]).any(axis=1)) / 48000
        said = compare(one, other)["sound"]
        assert len(differ) > 1000 and all(((t0 - 3e-5 <= differ) & (differ <= t1 + 0.003)).any() for t0, t1 in said)
        assert np.all(np.any([(t0 - 3e-5 <= differ) & (differ <= t1 + 0.003) for t0, t1 in said], axis=0))


def test_every_voice_sounds_and_at_other_rates_too():
    notes = [{"voice": name, "frequency": 220, "start": i / 2, "duration": 0.4} for i, name in enumerate(voices())]
    for rate in (48000, 44100):
        sound = play(notes, len(notes) / 2, rate)
        for i, n in enumerate(notes):
            its = np.abs(sound[i * rate // 2:(i + 1) * rate // 2])
            assert 0.01 < its.max() < 1.5 and its[-rate // 20:].max() == 0, n["voice"]


def test_in_which_voices_a_seed_is_heard():
    names, low = list(voices()), {"bass": 82.4, "drum": 60}
    notes = [{"voice": name, "frequency": low.get(voices()[name]["kind"], 293.665), "start": 1.5 * i + 0.5 * k, "duration": 0.45, "seed": seed}
             for i, name in enumerate(names) for k, seed in enumerate((1, 2, 7919))]
    sound = play(notes, 1.5 * len(names))
    its = lambda i, k: sound[24000 * (3 * i + k):24000 * (3 * i + k + 1)]
    heard = {name for i, name in enumerate(names) if any((its(i, 0) != its(i, k)).any() for k in (1, 2))}
    assert heard == BY_CHANCE


def test_a_note_is_the_same_wherever_it_is():
    note = {"voice": "Dobro", "frequency": 200, "duration": 0.5, "seed": 3}
    alone = play([note], 1)
    later = play([{**note, "start": 7.01}, {**note, "voice": "Banjo", "start": 6.9}, {**note, "voice": "Banjo", "start": 6.9, "seed": 4}], 9)
    other = play([{**note, "voice": "Banjo", "start": 6.9}, {**note, "voice": "Banjo", "start": 6.9, "seed": 4}], 9)
    assert np.abs(later[336480:336480 + 24000] - other[336480:336480 + 24000] - alone[:24000]).max() < 1e-6


def test_the_recorded_instruments_are_the_browsers_to_the_last_bit():
    known, table = json.loads((ROOT / "tests" / "notes.json").read_text())["plain"], voices()  # (tests/notes.cjs)
    recorded = [name for name in table if "recording" in table[name]]
    sound = play([{"voice": v, "frequency": 220, "start": i, "duration": 0.8, "gain": 0.5, "pan": 0.25, "seed": 7} for i, v in enumerate(recorded)], len(recorded))
    assert len(recorded) == 13 and {v: zlib.crc32(sound[48000 * i:48000 * (i + 1), 0].tobytes()) for i, v in enumerate(recorded)} == {v: known[v] for v in recorded}


def test_a_note_follows_its_curves():
    n = {"voice": "Vibes", "frequency": [[0, 400], [0.4, 400], [0.7, 600], [1, 500]], "gain": [[0, 0.1], [0.5, 0.4], [0.5, 0.2], [1.5, 0]],
         "vibrato": [{"depth": 0.3, "rate": 7, "from": 0.05, "until": 0.37}, {"depth": 0.5, "rate": 5.5, "from": 1.05, "over": 0.2}], "start": 0.0123, "duration": 1.5}
    sound, flat = (play([x], 1.6)[round(0.0123 * 48000):, 0].astype(float) for x in (n, {**n, "gain": 1}))
    t = np.arange(len(sound)) / 48000
    turns = np.cumsum([note_at(n, x)["frequency"] for x in t + 0.5 / 48000]) / 48000
    left = np.convolve(sound * np.exp(-2j * np.pi * turns), np.hanning(961), "same")[960:int(1.35 * 48000):480]  # stands still, if it follows
    assert np.abs(np.diff(np.unwrap(np.angle(left)))).max() < 0.02
    for x in (0.1, 0.45, 0.6, 1.2):
        s = slice(int(48000 * x) - 240, int(48000 * x) + 240)
        assert abs(np.sqrt((sound[s] ** 2).sum() / (flat[s] ** 2).sum()) / note_at(n, x)["gain"] - 1) < 0.002


def test_what_stays_is_a_number_and_a_recording_can_be_duller_than_it_is():
    n = {"voice": "Dobro", "frequency": 196, "duration": 0.6, "gain": 0.4}
    assert np.array_equal(play([n], 1), play([{**n, "frequency": [[0, 196], [1, 196]], "gain": [[0, 0.9], [0, 0.4]], "vibrato": {"depth": 0, "rate": 5}}], 1))
    high = lambda b: np.abs(np.fft.rfft(play([{**n, "brightness": b}], 1)[:, 0]))[3000:].max()
    assert high(0.1) == high(0.9) and 0.3 < high([[0, 0], [2, 0.001]]) / high(0.5) < 0.6 and 1.6 < high([[0, 0.8], [2, 0.801]]) / high(0.5) < 3


def test_the_files(tmp_path):
    one = perform(MOODS["Cognitive Surrender"], seed=1, phrases=1, parts=["melody", "bass"])
    (tmp_path / "one.json").write_text(json.dumps(one))
    subprocess.run([sys.executable, "-m", "ambient.offline", tmp_path / "one.json", tmp_path / "out", "--stems"], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == ["bass.wav", "melody.wav", "mix.wav"]
    data = (tmp_path / "out" / "mix.wav").read_bytes()
    assert data[:4] == b"RIFF" and int.from_bytes(data[4:8], "little") == len(data) - 8 and np.array_equal(np.frombuffer(data[46:], "<f4").reshape(-1, 2), render(one)["mix"])


def test_what_makes_no_sense_is_refused():
    with pytest.raises(Invalid, match="string is a whole number from 1 to 6, not 7"):
        play([{"voice": STRING, "frequency": 220, "duration": 1, "string": 7}], 1)
    with pytest.raises(Invalid, match="the stem all has no part kazoo"):
        render(perform(MOODS["Dawn"], seed=1, phrases=1), stems={"all": ["kazoo"]})


# Played by hand (ambient/articulation.py)

def tuned(x, hz):
    """How many cents off a pitch a short piece of sound is, by its first four partials."""
    window, t = np.hanning(len(x)), np.arange(len(x)) / 48000
    loud = {c: sum(abs(np.sum(x * window * np.exp(-2j * np.pi * k * hz * 2 ** (c / 1200) * t))) for k in range(1, 5)) for c in range(-80, 81, 2)}
    return max(loud, key=loud.get)


def test_a_slide_is_heard_where_the_hand_goes_and_a_string_is_silent_once_it_is_stopped():
    made_up = merge(MOODS["Red Wing"], {"melody": {"style": "Phrases"}})  # a line over its chords, with slides
    p = perform(made_up, seed=1, phrases=4, parts=["melody"], articulation={"slide": {"leaves": -0.12, "path": "even"}, "damp": 0.05})
    notes = {n["id"]: n for n in p["notes"]}
    strokes = [g for g in p["gestures"] if len(g["notes"]) == 2 and 0.12 < notes[g["notes"][1]["id"]]["start"] - g["at"] < 1 and g["damp"]][:8]
    events = {e["id"]: e for e in p["events"]}
    sound = play([{**events[g["id"]], "start": 5 * i} for i, g in enumerate(strokes)], 5 * len(strokes))[:, 0]
    assert len(strokes) == 8
    for i, g in enumerate(strokes):
        its, a, b = sound[240000 * i:240000 * (i + 1)], *(notes[n["id"]] for n in g["notes"])
        at = b["start"] - g["at"]
        still = round((g["until"] - g["at"]) * 48000)
        assert np.abs(its[still + 128:]).max() < 1e-12 and np.abs(its[still - 2880:still]).max() > 1e-3
        if g["until"] - b["start"] > 0.2:
            assert abs(tuned(its[round((at + 0.02) * 48000):][:7200], b["frequency"])) <= 8, (a["id"], b["id"])
        middle = events[g["id"]] | {"start": 0}
        assert abs(tuned(its[round((at - 0.075) * 48000):][:1440], note_at(middle, at - 0.06)["frequency"])) <= 40  # (0.03 s of it, on its way)


def test_from_when_on_a_stroke_is_another():
    p = perform(BAND, seed=1, phrases=1, tune=SLIDES, parts=["melody"], articulation={"vibrato": {"depth": 0.2, "least": 1}})  # (none before the hammer)
    n = next(n for g in p["gestures"] for n in p["notes"] if n["id"] == g["id"] and g["until"] - g["at"] > 1 and n["fret"] and "vibrato" in n.get("articulation", {}))
    slid = next(n for n in p["notes"] if n["how"] == "hammer")
    sound = render(p, duration=8)["mix"]
    for x, after in (({"change": n["id"], "level": [[0.5, 0], [0.7, -9]]}, n["start"] + 0.5), ({"change": n["id"], "off": [[0.3, 0], [0.31, 40]]}, n["start"] + 0.3), ({"change": n["id"], "rings": 0.6}, n["start"] + 0.6),
                     ({"change": n["id"], "again": 0.45}, n["start"] + 0.44), ({"change": n["id"], "vibrato": 0.4}, n["start"] + 0.15), ({"change": slid["id"], "slide": {"leaves": -0.05, "arrives": 0.05}}, slid["start"] - 0.05), ({"change": n["id"], "rings": 0.7, "damp": 0.2}, n["start"] + 0.7)):
        q = vary(p, interventions=x)
        differ = np.flatnonzero((render(q, duration=8)["mix"] != sound).any(axis=1)) / 48000
        said = compare(p, q)
        assert said["first"]["start"] - 1e-6 <= differ[0] <= said["first"]["start"] + 0.02 and (after is None or abs(said["first"]["start"] - after) < 0.004), (x, differ[0], said["first"])
        assert np.all(np.any([(t0 - 3e-5 <= differ) & (differ <= t1 + 0.003) for t0, t1 in said["sound"]], axis=0)), x


STRING = "Dobro (string)"
MEASURED = json.loads((ROOT / "tools" / "strings.json").read_text())


def spectrum(x, seconds=1.0):
    """What there is at a frequency, as a level in dB, and where its peak is within so many Hz."""
    n, size = round(seconds * 48000), 1 << 20
    found, bin_ = np.abs(np.fft.rfft(x[:n].astype(float) * np.blackman(n), size)) / np.blackman(n).sum() * 2, 48000 / size
    def peak(hz, within=2.0):
        low = round((hz - within) / bin_)
        k = low + int(np.argmax(found[low:round((hz + within) / bin_)]))
        return k * bin_, 20 * np.log10(found[k] + 1e-12)
    return peak


def strings(*notes, seconds=3):
    """Notes of the voice that has strings, each by itself."""
    sound = play([{"voice": STRING, "start": seconds * i, "duration": seconds - 0.1, "pan": -1, **n} for i, n in enumerate(notes)], seconds * len(notes))[:, 0]
    return [sound[round(48000 * seconds * i):round(48000 * seconds * (i + 1))] for i in range(len(notes))]


def sharp(m, hz, k, tension=1.0):
    """Where partial m of a string is that is as stiff as it was measured."""
    B = MEASURED["stiffness"][k - 1] * hz ** 2 / tension ** 2
    return m * hz * ((1 + B * m * m) / (1 + B)) ** 0.5


def test_each_string_is_as_stiff_as_it_was_measured():
    notes = [(1, 293.665), (2, 293.665), (4, 293.665), (6, 98.0), (6, 110.0)]
    for (k, hz), x in zip(notes, strings(*({"string": k, "frequency": hz} for k, hz in notes))):
        peak = spectrum(x[4800:])
        for m in (1, 2, 5, 9, 12):
            assert abs(1200 * np.log2(peak(sharp(m, hz, k))[0] / sharp(m, hz, k))) < 0.3, (k, hz, m)
    # the same string tuned down is slack: its tension goes with the square of its open note, and its stiffness counts for more
    down, = strings({"string": 4, "frequency": 110.0, "open": 110.0})
    f = sharp(12, 110.0, 4, tension=(110.0 / MEASURED["open"][3]) ** 2)
    assert abs(spectrum(down[4800:])(f)[0] - f) < 0.3 and f > sharp(12, 110.0, 4) + 3


def test_which_string_plays_a_note_is_heard():
    lost, fourth = [], []
    for x in strings(*({"string": k, "frequency": 293.665} for k in (1, 2, 3, 4))):
        high = np.fft.irfft(np.fft.rfft(x) * (np.fft.rfftfreq(len(x), 1 / 48000) > 2000))
        level = lambda at: 10 * np.log10((high[round(at * 48000):][:4800] ** 2).mean())
        lost.append(level(0.05) - level(1.05))
        peak = spectrum(x[2400:], 0.25)
        fourth.append(peak(4 * 293.665, 8)[1] - peak(293.665, 8)[1])
    assert lost == sorted(lost) and lost[0] < 22 and lost[3] > 38  # the thicker the string, the sooner its highs are gone
    assert fourth[0] > fourth[2] + 6  # picked at the same place of the string, but not of what sounds of it


def test_where_a_string_is_picked_is_heard():
    middle, quarter, usual, same = strings({"frequency": 293.665, "pick": 0.5}, {"frequency": 293.665, "pick": 0.25}, {"frequency": 293.665},
                                           {"frequency": 293.665, "string": 1, "open": 293.665, "pick": MEASURED["pick"]})
    second, fourth = ([spectrum(x[2400:], 0.5)(m * 293.665, 6)[1] for x in (middle, quarter)] for m in (2, 4))
    assert second[1] - second[0] > 15 and abs(fourth[1] - fourth[0]) < 3  # a string picked in its middle has no even partials, or next to none
    assert np.array_equal(usual, same)  # if nothing is said, it is the highest string that has the note, as a dobro is tuned


def test_a_string_bends_and_its_body_stays():
    hz, up = 220.0, 220.0 * 2 ** (5 / 12)
    slid, plain = strings({"frequency": [[0, hz], [0.2, hz], [0.4, up]], "string": 3}, {"frequency": up, "string": 3})
    here, there = (spectrum(x[24000:], 1) for x in (slid, plain))
    for m in range(1, 9):
        assert abs(1200 * np.log2(here(sharp(m, up, 3))[0] / there(sharp(m, up, 3))[0])) < 0.5
    # picked at 220 Hz, where one of its partials is under a peak of the body, that goes out from under it
    at = lambda f: float(np.interp(np.log(f), np.linspace(np.log(MEASURED["low"]), np.log(MEASURED["high"]), len(MEASURED["body"])), MEASURED["body"]))
    m = max(range(1, 9), key=lambda m: at(m * hz) - at(m * up))
    before = spectrum(slid, 0.18)(m * hz, 12)[1]
    assert at(m * hz) - at(m * up) > 5 and before - spectrum(slid[19200:], 0.18)(m * up, 12)[1] > 5


def test_a_performance_on_strings():
    one = perform(BAND, seed=1, phrases=1, tune=SLIDES, parts=["melody"], articulation={"pick": [0.1, 0.2], "hammer": 0.3})
    using = {"Dobro": STRING}
    sound, plain = render(one, voices=using)["mix"], render(one)["mix"]
    picked = {g["id"] for g in one["gestures"] if g["by"] == "pick" and g["at"] > 1 and g["until"] - g["at"] > 0.3}
    n = next(n for n in one["notes"] if n["id"] in picked and n["string"] < 3)
    for x in ({"change": n["id"], "pick": 0.45}, {"change": n["id"], "string": n["string"] + 1}, {"change": n["id"], "brightness": [[0, 0.5], [0.05, 0.5], [0.1, 0.9]]}):
        other = vary(one, interventions=x)
        said, differ = compare(one, other, voices=using), np.flatnonzero((render(other, voices=using, duration=len(sound) / 48000)["mix"] != sound).any(axis=1)) / 48000
        assert len(differ) > 1000 and -1e-4 < differ[0] - said["first"]["start"] < 0.005
        assert np.all(np.any([(t0 - 3e-5 <= differ) & (differ <= t1 + 0.003) for t0, t1 in said["sound"]], axis=0))
        if "pick" in x:  # and a recording knows nothing of it
            assert compare(one, other)["sound"] == [] and np.array_equal(render(other)["mix"], plain)


@pytest.mark.parametrize("meant", [None, 0.9])
def test_which_voices_are_the_same_until_shortly_before_their_end(meant):
    """Those of which it is said; and each, if the two were meant to be as long. Then it is over."""
    names = [*(sorted(EVEN) if meant is None else voices()), STRING]
    held = {"attack": 0.1, "release": 0.3, **({"meant": meant} if meant else {})}
    pairs = [[{"voice": v, "frequency": 220, "start": 4 * i + 2 * k, "duration": d, "seed": 5, **held} for k, d in enumerate((0.7, 1.5))] for i, v in enumerate(names)]
    sound = play([n for pair in pairs for n in pair], 4 * len(pairs))
    for short, long in pairs:
        x, y = (sound[48000 * n["start"]:][:96000] for n in (short, long))
        same = round((0.7 - fades(short)) * 48000)
        assert np.array_equal(x[:same], y[:same]) and np.abs(x[:same]).max(initial=1 if same <= 4800 else 0) > 0.001, short["voice"]
        assert np.abs(x[round(0.7 * 48000) + 128:]).max() == 0 == np.abs(y[round(1.5 * 48000) + 128:]).max(), short["voice"]


def test_in_what_time_a_held_note_grows_and_dies_away():
    """If it does not say so: as the renderer has it, and who asks when a note begins to fade out."""
    held = [v for v, x in voices().items() if x["kind"] in ("held", "texture", "bass")]
    for n in ({"voice": v, "frequency": 110, "duration": 0.008 * k, **more} for v in held for k in (2, 25, 500) for more in ({}, {"release": 0.2}, {"meant": 1.6}, {"attack": 0.1, "meant": 0.08})):
        fields = line(n, 48000).split()
        assert [float(x) for x in fields[9:11]] == pytest.approx(swell(n)), n
    assert len(held) == 25


def test_a_note_that_is_as_long_as_it_was_meant_to_be():
    """What it was meant to be is nothing to hear then; and else it has the shape of a note so long."""
    notes = [{"voice": v, "frequency": 220, "start": i, "duration": 0.8} for i, v in enumerate(voices())]
    assert np.array_equal(play(notes, len(notes)), play([{**n, "meant": 0.8005} for n in notes], len(notes)))
    bell = {"voice": "Vibes", "frequency": 440, "duration": 0.5}
    short, meant, long = (np.abs(play([{**bell, **x}], 2)[:, 0]) for x in ({}, {"meant": 1.6}, {"duration": 1.6}))
    assert np.array_equal(meant[:23000], long[:23000]) and meant[24200:].max() == 0 and short[12000:20000].max() < 0.7 * long[12000:20000].max()
