#!/usr/bin/env python3
"""Measure the single notes' voices (tools/notes.py) and write tools/levels.json: the gain in dB that makes each as loud
as the others.

    /usr/bin/python3 tools/level_notes.py

A note of a second (a drum: 0.3 s) at a few pitches in the middle of the voice's range, at brightness and motion 0.5,
is brought to -14 LUFS over its loudest 0.4 s (ITU-R BS.1770), or to a peak of -1 dBFS if it would pass that first: the
drums and the crackle do. Run it again when an instrument changes. Needs Csound 6 with its Python module (Debian's
python3-csound), NumPy and the `flac` program.
"""

import json
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import notes  # noqa: E402
from ambient import samples  # noqa: E402

LEVELS = ROOT / "tools" / "levels.json"
LOUD, PEAK = -14.0, -1.0  # LUFS, dBFS
RATE, BLOCK = 48000, 128
UNCHANGING = [0, 0, 0, 0, 0]  # the end of a note's line (web/notes.js): no curves and no vibrato; and it ends when it was meant to


def pitches(name: str, voice: dict) -> list[float]:
    if name in ("Thump", "Kick", "Acoustic kick"):
        return [50, 58, 82]
    if name == "Glint":
        return [880, 1320, 1760]
    return {"bass": [55, 82.4, 110], "drum": [440], "texture": [440]}.get(voice["kind"], [220, 330, 440, 660])


def csound(code: str, recording: str | None = None):
    """Csound begun with an orchestra, which has room for the recording if there is one (notes.tables)."""
    import ctcsound
    ctcsound.csoundInitialize(ctcsound.CSOUNDINIT_NO_SIGNAL_HANDLER | ctcsound.CSOUNDINIT_NO_ATEXIT)  # so that a signal ends it
    cs = ctcsound.Csound()
    cs.createMessageBuffer(False)  # keep what it says to itself
    for option in ("-n", "-d", "-m0"):
        cs.setOption(option)
    if cs.compileOrc(code):
        raise SystemExit("the orchestra did not compile")
    cs.readScore("f 0 z\n")
    cs.start()
    if recording:
        raw = subprocess.run(["flac", "-sdc", "--force-raw-format", "--endian=little", "--sign=signed",
                              str(ROOT / "recordings" / f"{recording}.flac")], capture_output=True, check=True)
        sound = np.frombuffer(raw.stdout, "<i2") / 32768
        for table, at, length in samples.parts(recording):
            cs.tableCopyIn(table, sound[at:at + length].copy())
    return cs


def sound_of(cs, seconds: float) -> np.ndarray:
    out = []
    for _ in range(int(seconds * RATE / BLOCK) + 4):
        cs.performKsmps()
        out.append(cs.spout().copy())
    cs.cleanup()
    return np.concatenate(out).reshape(-1, cs.nchnls())


def render(voice: dict, hz: float, seconds: float) -> np.ndarray:
    """One note, in the middle, as web/notes.js sends it."""
    recording = voice.get("recording")
    cs = csound(notes.orchestra() + (notes.tables(recording) if recording else ""), recording)
    values = notes.values(voice["kind"], hz, seconds)
    cs.inputMessage(" ".join(map(str, ["i", 3, 0, 0.01, 2, voice["instrument"], seconds, *values, 0, 0.5 ** 0.5, 0.5 ** 0.5, 0.5, 0.5, 1, 0, *UNCHANGING])))
    return sound_of(cs, seconds)[:, :2]


def powers(x: np.ndarray, window: float = 0.4) -> np.ndarray:
    """How strong a sound is to the ear in every stretch this long (ITU-R BS.1770): its K-weighted power."""
    n = 1 << (len(x) + RATE).bit_length()  # a power of two: any other length may take a hundred times as long
    z = np.exp(-2j * np.pi * np.fft.rfftfreq(n))
    weight = ((1.53512485958697 - 2.69169618940638 * z + 1.19839281085285 * z ** 2) / (1 - 1.69065929318241 * z + 0.73248077421585 * z ** 2)
              * (1 - 2 * z + z ** 2) / (1 - 1.99004745483398 * z + 0.99007225036621 * z ** 2))
    y = np.fft.irfft(np.fft.rfft(x, n, axis=0) * weight[:, None], n, axis=0)[:len(x)]
    total, w = np.concatenate([[0], np.cumsum((y ** 2).sum(axis=1))]), min(int(window * RATE), len(x))
    return (total[w:] - total[:-w]) / w


def loudness(x: np.ndarray) -> float:
    """Its loudest moment, LUFS."""
    return -0.691 + 10 * np.log10(powers(x).max())


def level(name: str) -> float:
    voice = notes.voices()[name]
    seconds = 0.3 if voice["kind"] == "drum" else 1.0
    found = [render(voice, hz, seconds) for hz in pitches(name, voice)]
    loud = np.mean([loudness(x) for x in found])
    peak = 20 * np.log10(max(np.abs(x).max() for x in found) * 2 ** 0.5)  # were it all on one side
    return round(float(min(LOUD - loud, PEAK - peak)), 1)


if __name__ == "__main__":
    names = list(notes.voices())
    with ProcessPoolExecutor(4) as pool:
        levels = dict(zip(names, pool.map(level, names)))
    LEVELS.write_text(json.dumps(levels, indent=1) + "\n")
    print(f"{len(levels)} voices, {min(levels.values())} to {max(levels.values())} dB")
