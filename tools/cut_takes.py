#!/usr/bin/env python3
"""Cut an instrument out of takes, one note of it to a FLAC file, into what the synth plays it from, as tools/cut_recordings.py does with a SoundFont.

    tools/cut_takes.py FOLDER NAME LONGEST TAKE...

A TAKE is a file in FOLDER without its ending, and begins with its note: C#4_s5_04. Of each this keeps what comes from 2 ms before the string is struck to
LONGEST seconds after that, with a fade over the last 0.3. The pick on the string just before, which can take 50 ms, is left out, or no two notes would begin
as soon as each other. A take is for the keys that are nearer to it than to the others. Its `root` is the pitch that it was measured at, and its `gain` makes
its loudest 0.4 s as loud (ITU-R BS.1770) as those of the others: takes often come each at a peak of their own. Nothing else is done to them. Needs NumPy and
the `flac` program.
"""
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))  # (so that it also runs with python3 -I, as it should where the takes came from somewhere else)
from cut_recordings import RATE, store  # noqa: E402
from level_notes import powers  # noqa: E402

NOTES = {n: i for i, n in enumerate("C C# D D# E F F# G G# A A# B".split())}
BEFORE, FADE = 0.002, 0.3  # s
LOUD = 0.02  # how strong (the root of its K-weighted power) a sample's loudest 0.4 s is, once its gain is on it


def key(take: str) -> int:
    note = take.split("_")[0]
    return 12 * (int(note[-1]) + 1) + NOTES[note[:-1]]


def read(path: Path) -> np.ndarray:
    """The samples of a FLAC or a WAVE file, a column to a channel, at the rate that the synth has."""
    head = path.read_bytes()[:42]
    if head[:4] == b"RIFF":
        with wave.open(str(path)) as w:
            rate, channels, bits, raw = w.getframerate(), w.getnchannels(), 8 * w.getsampwidth(), w.readframes(w.getnframes())
    elif head[:4] == b"fLaC":
        facts = int.from_bytes(head[18:26], "big")
        rate, channels, bits, raw = facts >> 44, (facts >> 41 & 7) + 1, (facts >> 36 & 31) + 1, b""
    else:
        raise SystemExit(f"{path} is neither a FLAC nor a WAVE file")
    if rate != RATE or bits not in (16, 24):
        raise SystemExit(f"{path}: {rate} Hz, {bits} bits: not handled")
    raw = raw or subprocess.run(["flac", "-sdc", "--force-raw-format", "--endian=little", "--sign=signed", str(path)], capture_output=True, check=True).stdout
    b = np.frombuffer(raw, np.uint8).reshape(-1, bits // 8).astype(np.int64)
    x = sum(b[:, i] << 8 * i for i in range(bits // 8))
    return ((x - (x >> bits - 1 << bits)) / 2 ** (bits - 1)).reshape(-1, channels)


def struck(x: np.ndarray) -> int:
    """Where the string is let go: where the envelope passes an eighth of the most that it has in the first 0.12 s, on its way to a third of that."""
    ms = RATE // 1000
    e = np.sqrt(np.convolve(x[:RATE // 5] ** 2, np.ones(ms) / ms, "same"))[:RATE * 12 // 100]
    i = int(np.argmax(e > 0.35 * e.max()))
    while i and e[i - 1] > 0.12 * e.max():
        i -= 1
    return i


def pitch(x: np.ndarray, midi: int) -> float:
    """Hz, a quarter of a second in: the strongest partial within 0.8 of a half step of the note."""
    hz, size, w = 440 * 2 ** ((midi - 69) / 12), 1 << 20, x[RATE // 4:RATE // 4 + (1 << 16)]
    s, f = np.abs(np.fft.rfft(w * np.hanning(len(w)), size)), np.fft.rfftfreq(size, 1 / RATE)
    near = np.flatnonzero(abs(np.log2(np.maximum(f, 1) / hz)) < 0.8 / 12)
    return float(f[near[np.argmax(s[near])]])


def main() -> None:
    if len(sys.argv) < 5:
        raise SystemExit(__doc__)
    folder, name, longest, takes = Path(sys.argv[1]), sys.argv[2], float(sys.argv[3]), sorted(sys.argv[4:], key=key)
    keys, out = [key(t) for t in takes], []
    if len(set(keys)) != len(keys):
        raise SystemExit("two takes of one note")
    lines = [0, *((a + b) // 2 + 1 for a, b in zip(keys, keys[1:])), 128]
    for take, midi, a, b in zip(takes, keys, lines, lines[1:]):
        x = read(folder / f"{take}.flac")[:, 0]
        at = max(0, struck(x) - round(BEFORE * RATE))
        x = x[at:at + round(longest * RATE)]
        fade = round(FADE * RATE)
        x = x * np.minimum(1, np.arange(1, len(x) + 1) / (RATE // 1000)) * np.minimum(1, np.arange(len(x), 0, -1) / fade)
        x = x * LOUD / np.sqrt(powers(x[:, None]).max())
        out.append({"keys": [a, b - 1], "root": round(pitch(x, midi), 6), "loop": None, "sound": x})
        print(f"{take}: from {1000 * at / RATE:.1f} ms on, keys {a} to {b - 1}, {1200 * np.log2(out[-1]['root'] / 440 / 2 ** ((midi - 69) / 12)):+.1f} cents")
    store(name, out)


if __name__ == "__main__":
    main()
